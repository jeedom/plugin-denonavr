<?php
/* Tests du plugin, sans ampli ni Jeedom : php tests/run.php (extension simplexml requise) */
require_once __DIR__ . '/stubs.php';
// La classe du plugin charge le core par un chemin relatif : on l'évalue sans cette ligne, les stubs en tiennent lieu
$source = file_get_contents(__DIR__ . '/../core/class/denonavr.class.php');
eval('?>' . preg_replace('/^require_once .*$/m', '', $source, 1));

function newAmp($_config = array()) {
	com_http::$actions = array();
	com_http::$reachable = true;
	com_http::$actionsReachable = true;
	log::$messages = array();
	$eqLogic = new denonavr();
	$eqLogic->config = array_merge(array('ip' => '192.0.2.1', 'zone' => 'main', 'mode' => 'H', 'canBeShutdown' => 1), $_config);
	cmd::$eqLogic = $eqLogic;
	eqLogic::$all = array($eqLogic);
	$eqLogic->postSave();
	return $eqLogic;
}
function state($_eqLogic, $_logicalId) {
	return $_eqLogic->cmds[$_logicalId]->state;
}
function send($_eqLogic, $_logicalId, $_options = array()) {
	com_http::$actions = array();
	$_eqLogic->cmds[$_logicalId]->execute($_options);
	return com_http::$actions;
}
function same($_expected, $_actual) {
	if ($_expected !== $_actual) {
		throw new Exception('attendu ' . var_export($_expected, true) . ', obtenu ' . var_export($_actual, true));
	}
}
const DIRECT = 'http://192.0.2.1:8080/goform/formiPhoneAppDirect.xml?';

$tests = array(
	'lecture de la zone principale' => function () {
		$amp = newAmp();
		same(array(1, 'TV', -48.0, 0, 'Direct'), array(state($amp, 'power_state'), state($amp, 'input'), state($amp, 'volume'), state($amp, 'mute_state'), state($amp, 'sound_mode')));
	},
	'lecture de la zone 2' => function () {
		$amp = newAmp(array('zone' => '2'));
		same(array(0, -40.0), array(state($amp, 'power_state'), state($amp, 'volume')));
		same(false, isset($amp->cmds['sound_mode_set']));
	},
	'entrées renommées, en double et masquées' => function () {
		$amp = newAmp();
		same('Box TV', $amp->cmds['DVD']->getName());
		same('PC (Blu-ray)', $amp->cmds['BD']->getName());
		same('PC (Media Player)', $amp->cmds['MPLAY']->getName());
		same(false, isset($amp->cmds['CD']));
	},
	'un second enregistrement ne change rien' => function () {
		$amp = newAmp();
		$names = array_map(function ($_cmd) { return $_cmd->getName(); }, $amp->cmds);
		$amp->postSave();
		same($names, array_map(function ($_cmd) { return $_cmd->getName(); }, $amp->cmds));
	},
	'ordres en mode Heos' => function () {
		$amp = newAmp();
		same(array(DIRECT . 'ZMON'), send($amp, 'on'));
		same(array(DIRECT . 'ZMOFF'), send($amp, 'off'));
		same(array(DIRECT . 'MUON'), send($amp, 'mute'));
		same(array(DIRECT . 'SIBD'), send($amp, 'BD'));
		same(array(DIRECT . 'MSMOVIE'), send($amp, 'sound_mode_set', array('select' => 'MOVIE')));
		same(array(), send($amp, 'sound_mode_set', array('select' => '')));
		same(array(), send($amp, 'refresh'));
	},
	'la liste des modes audio suit le mode réel' => function () {
		$amp = newAmp();
		same('DIRECT', state($amp, 'sound_mode_key'));
		same($amp->cmds['sound_mode_key']->getId(), $amp->cmds['sound_mode_set']->getValue());
		$amp->applyChanges(array('sound_category' => 'GAM'));
		$amp->applyChanges(array('sound_mode' => 'Dolby Audio - Dolby Surround'));
		same('GAME', state($amp, 'sound_mode_key'));
		$amp->applyChanges(array('sound_category' => 'MOV'));
		same('MOVIE', state($amp, 'sound_mode_key'));
		$amp->applyChanges(array('sound_category' => 'PUR')); // la catégorie arrive avant le libellé
		same('DIRECT', state($amp, 'sound_mode_key'));
		$amp->applyChanges(array('sound_category' => 'XXX'));
		same('', state($amp, 'sound_mode_key')); // affiché « Inconnu »
		$amp->applyChanges(array('sound_mode' => 'Stereo'));
		same('STEREO', state($amp, 'sound_mode_key'));
	},
	'conversion du volume' => function () {
		$amp = newAmp();
		foreach (array(-79 => '01', -48 => '32', 0 => '80', 19 => '98') as $db => $absolute) {
			same(array(DIRECT . 'MV' . $absolute), send($amp, 'volume_set', array('slider' => $db)));
		}
	},
	'ordres en zone 2' => function () {
		$amp = newAmp(array('zone' => '2'));
		same(array(DIRECT . 'Z2OFF'), send($amp, 'off'));
		same(array(DIRECT . 'Z240'), send($amp, 'volume_set', array('slider' => -40)));
	},
	'port configuré, en mode Standard' => function () {
		$amp = newAmp(array('mode' => '', 'port' => '8123'));
		same(array('http://192.0.2.1:8123/MainZone/index.put.asp?cmd0=PutZone_OnOff%2FON'), send($amp, 'on'));
	},
	'mode Standard sur un modèle récent : avertissement' => function () {
		newAmp(array('mode' => ''));
		same(true, count(log::$messages) > 0 && strpos(log::$messages[0], 'mode d\'API Heos') !== false);
	},
	'éteint seulement après deux lectures en échec' => function () {
		$amp = newAmp();
		com_http::$reachable = false;
		$amp->updateInfo();
		same(1, state($amp, 'power_state'));
		$amp->updateInfo();
		same(0, state($amp, 'power_state'));
	},
	'un message de l\'ampli annule les échecs précédents' => function () {
		$amp = newAmp();
		com_http::$reachable = false;
		for ($i = 0; $i < 5; $i++) {
			$amp->updateInfo();
		}
		$amp->applyChanges(array('power_state' => 1, 'volume' => -43.5, 'inconnu' => 'x'));
		$amp->updateInfo();
		same(array(1, -43.5), array(state($amp, 'power_state'), state($amp, 'volume')));
	},
	'allumé dès le On, même si l\'interface n\'est pas prête' => function () {
		$amp = newAmp();
		send($amp, 'off');
		com_http::$reachable = false;
		send($amp, 'on');
		same(1, state($amp, 'power_state'));
	},
	'message clair si l\'ampli est injoignable' => function () {
		$amp = newAmp();
		com_http::$actionsReachable = false;
		try {
			send($amp, 'on');
		} catch (Exception $e) {
			same(0, strpos($e->getMessage(), 'Amplificateur injoignable'));
			return;
		}
		throw new Exception('aucune erreur remontée');
	},
	'ampli éteint : lectures espacées tant que le démon guette son retour' => function () {
		$amp = newAmp();
		com_http::$reachable = false;
		$amp->updateInfo();
		$amp->updateInfo();
		$reads = function () {
			com_http::$reads = 0;
			denonavr::cron();
			return com_http::$reads;
		};
		same(1, $reads()); // démon arrêté : la lecture chaque minute continue
		jeedom::$tmpFolder = sys_get_temp_dir() . '/denonavr-tests-' . getmypid();
		mkdir(jeedom::$tmpFolder);
		file_put_contents(jeedom::$tmpFolder . '/deamon.pid', getmypid());
		try {
			same((intval(date('i')) % 15 == 0) ? 1 : 0, $reads());
			com_http::$reachable = true;
			$amp->applyChanges(array('power_state' => 1));
			same(1, $reads()); // l'ampli est revenu
		} finally {
			unlink(jeedom::$tmpFolder . '/deamon.pid');
			rmdir(jeedom::$tmpFolder);
			jeedom::$tmpFolder = '/denonavr-tests-inexistant';
		}
	},
	'amplis écoutés par le démon' => function () {
		$heos = newAmp();
		$zone2 = newAmp(array('zone' => '2'));
		$standard = newAmp(array('mode' => '', 'ip' => '192.0.2.2'));
		eqLogic::$all = array($heos, $zone2, $standard);
		same(array('192.0.2.1'), denonavr::getDeamonDevices());
	},
);
$failed = 0;
foreach ($tests as $name => $test) {
	try {
		$test();
		echo "ok    $name\n";
	} catch (Throwable $e) {
		$failed++;
		echo "ECHEC $name : " . $e->getMessage() . "\n";
	}
}
echo count($tests) - $failed . '/' . count($tests) . " tests réussis\n";
exit($failed > 0 ? 1 : 0);
