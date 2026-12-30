<?php

/* This file is part of Jeedom.
*
* Jeedom is free software: you can redistribute it and/or modify
* it under the terms of the GNU General Public License as published by
* the Free Software Foundation, either version 3 of the License, or
* (at your option) any later version.
*
* Jeedom is distributed in the hope that it will be useful,
* but WITHOUT ANY WARRANTY; without even the implied warranty of
* MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
* GNU General Public License for more details.
*
* You should have received a copy of the GNU General Public License
* along with Jeedom. If not, see <http://www.gnu.org/licenses/>.
*/


/* Reçoit les changements annoncés par les amplificateurs et transmis par le démon */
require_once dirname(__FILE__) . '/../../../../core/php/core.inc.php';

$message = json_decode(file_get_contents('php://input'), true);
if (!is_array($message) || !isset($message['apikey']) || !jeedom::apiAccess($message['apikey'], 'denonavr')) {
	http_response_code(403);
	die();
}
if (!isset($message['ip']) || !isset($message['changes']) || !is_array($message['changes'])) {
	die();
}
foreach (eqLogic::byType('denonavr', true) as $eqLogic) {
	$zone = $eqLogic->getConfiguration('zone', 'main');
	if ($eqLogic->isHeos() && trim($eqLogic->getConfiguration('ip')) == $message['ip'] && isset($message['changes'][$zone])) {
		$eqLogic->applyChanges($message['changes'][$zone]);
	}
}
