"""Démon du plugin Jeedom denonavr.

Reste connecté à l'interface telnet des amplificateurs et transmet à Jeedom les changements
qu'ils annoncent (alimentation, entrée, volume, muet, mode audio). N'envoie que des questions,
jamais d'ordre. Aucune dépendance hors bibliothèque standard.
"""
import argparse
import json
import logging
import os
import re
import signal
import socket
import sys
import threading
import time
import urllib.request

TELNET_PORT = 23
RETRY_DELAY = 5      # secondes entre deux tentatives de connexion
ASK_DELAY = 2        # répète la question tant que l'ampli, en plein démarrage, n'y répond pas
BATCH_DELAY = 0.3    # regroupe les rafales (molette de volume)
SOURCES = {'PHONO', 'CD', 'TUNER', 'DVD', 'BD', 'TV', 'SAT/CBL', 'MPLAY', 'GAME', 'NET', 'BT', 'USB/IPOD', 'USB',
           '8K', 'AUX1', 'AUX2', 'AUX3', 'AUX4', 'AUX5', 'AUX6', 'AUX7', 'SOURCE'}
QUESTIONS = ('ZM?', 'SI?', 'MV?', 'MU?', 'SSSMG ?', 'SYSMI ?', 'Z2?', 'Z2MU?', 'Z3?', 'Z3MU?')


def volume(digits):
    """'36' => -44.0 dB, '365' => -43.5 dB (80 = 0 dB)"""
    return (int(digits) / 10 if len(digits) == 3 else int(digits)) - 80


def parse(line):
    """Traduit une ligne de l'ampli en liste de (zone, information, valeur)."""
    line = line.strip()
    if line == 'PWSTANDBY':
        return [(zone, 'power_state', 0) for zone in ('main', '2', '3')]
    if line in ('ZMON', 'ZMOFF'):
        return [('main', 'power_state', int(line == 'ZMON'))]
    if line in ('MUON', 'MUOFF'):
        return [('main', 'mute_state', int(line == 'MUON'))]
    if re.fullmatch(r'MV\d{2,3}', line):
        return [('main', 'volume', volume(line[2:]))]
    if line.startswith('SI') and line[2:] in SOURCES:
        return [('main', 'input', line[2:])]
    if line.startswith('SYSMI '):
        # Même libellé que celui de l'API HTTP, contrairement à MS...
        return [('main', 'sound_mode', line[6:].strip())]
    if line.startswith('SSSMG '):
        # Catégorie du mode audio : MOV (film), MUS (musique), GAM (jeu) ou PUR (direct)
        return [('main', 'sound_category', line[6:].strip())]
    match = re.fullmatch(r'Z([23])(.+)', line)
    if match:
        zone, value = match.groups()
        if value in ('ON', 'OFF'):
            return [(zone, 'power_state', int(value == 'ON'))]
        if value in ('MUON', 'MUOFF'):
            return [(zone, 'mute_state', int(value == 'MUON'))]
        if re.fullmatch(r'\d{2,3}', value):
            return [(zone, 'volume', volume(value))]
        if value in SOURCES:
            return [(zone, 'input', value)]
    return []


class Device(threading.Thread):
    def __init__(self, ip, send):
        super().__init__(daemon=True)
        self.ip = ip
        self.send = send

    def run(self):
        reachable = None
        while True:
            try:
                with socket.create_connection((self.ip, TELNET_PORT), 3) as sock:
                    if reachable is not True:
                        logging.info('%s : connecté', self.ip)
                        reachable = True
                    self.listen(sock)
                logging.debug("%s : connexion fermée par l'amplificateur", self.ip)
            except OSError as error:
                if reachable is not False:
                    logging.info('%s : injoignable (%s), nouvelle tentative toutes les %s s', self.ip, error, RETRY_DELAY)
                    reachable = False
            except Exception:
                logging.exception('%s : erreur inattendue', self.ip)
            time.sleep(RETRY_DELAY)

    @staticmethod
    def ask_all(sock):
        for question in QUESTIONS:
            sock.sendall((question + '\r').encode())
            time.sleep(0.05)

    def listen(self, sock):
        # Détecte une coupure franche (prise débranchée) sans attendre un message
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        for option, value in (('TCP_KEEPIDLE', 30), ('TCP_KEEPINTVL', 10), ('TCP_KEEPCNT', 3)):
            if hasattr(socket, option):
                sock.setsockopt(socket.IPPROTO_TCP, getattr(socket, option), value)
        self.ask_all(sock)
        asked_again = False
        buffer, pending, deadline = '', {}, None
        ask_at = time.monotonic() + ASK_DELAY  # None dès que l'état de la zone principale est connu
        try:
            while True:
                wake_at = min((moment for moment in (deadline, ask_at) if moment), default=None)
                sock.settimeout(max(0.01, wake_at - time.monotonic()) if wake_at else None)
                try:
                    data = sock.recv(4096)
                    if not data:
                        return
                    buffer += data.decode('utf-8', 'replace')
                    *lines, buffer = buffer.split('\r')
                    for line in lines:
                        for zone, name, value in parse(line):
                            pending.setdefault(zone, {})[name] = value
                            deadline = deadline or time.monotonic() + BATCH_DELAY
                            if (zone, name) == ('main', 'power_state'):
                                ask_at = None
                except socket.timeout:
                    pass
                if ask_at and time.monotonic() >= ask_at:
                    sock.sendall(b'ZM?\r')
                    ask_at = time.monotonic() + ASK_DELAY
                    asked_again = True
                elif not ask_at and asked_again:
                    # L'ampli répond enfin : les premières questions (volume, entrée...) avaient été ignorées
                    asked_again = False
                    self.ask_all(sock)
                if deadline and time.monotonic() >= deadline:
                    changes, pending, deadline = pending, {}, None
                    self.send(self.ip, changes)
        finally:
            if pending:
                self.send(self.ip, pending)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', required=True)
    parser.add_argument('--pid', required=True)
    parser.add_argument('--loglevel', default='error')
    args = parser.parse_args()
    level = {'debug': logging.DEBUG, 'info': logging.INFO, 'warning': logging.WARNING}.get(args.loglevel, logging.ERROR)
    logging.basicConfig(level=level, format='[%(asctime)s][%(levelname)s] %(message)s', datefmt='%Y-%m-%d %H:%M:%S')
    with open(args.config, encoding='utf-8') as file:
        config = json.load(file)

    def send(ip, changes):
        logging.debug('%s : %s', ip, changes)
        body = json.dumps({'apikey': config['apikey'], 'ip': ip, 'changes': changes}).encode()
        for attempt in range(3):
            try:
                request = urllib.request.Request(config['callback'], body, {'Content-Type': 'application/json'})
                with urllib.request.urlopen(request, timeout=10) as response:
                    response.read()
                return
            except OSError as error:
                logging.warning('Jeedom ne répond pas (essai %s/3) : %s', attempt + 1, error)
                time.sleep(1)

    def stop(*_):
        try:
            os.remove(args.pid)
        except OSError:
            pass
        os._exit(0)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    with open(args.pid, 'w', encoding='utf-8') as file:
        file.write(str(os.getpid()))
    logging.info('Démarrage, %s amplificateur(s)', len(config['devices']))
    for ip in config['devices']:
        Device(ip, send).start()
    while True:
        time.sleep(3600)


if __name__ == '__main__':
    sys.exit(main())
