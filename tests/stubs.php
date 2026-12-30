<?php
/* Version minimale des classes du core Jeedom utilisées par le plugin */
function __($_text, $_file = '') {
	return $_text;
}
if (!function_exists('mb_strtolower')) {
	function mb_strtolower($_text) {
		return strtolower($_text);
	}
}
function cleanComponanteName($_name) {
	return preg_replace('/\s+/', ' ', strip_tags(str_replace(array('&', '#', ']', '[', '%', "\\", '/', "'", '"', '*'), '', $_name)));
}
class log {
	public static $messages = array();
	public static function add($_plugin, $_level, $_message) {
		self::$messages[] = $_level . ': ' . $_message;
	}
}
class jeedom {
	public static $tmpFolder = '/denonavr-tests-inexistant';
	public static function getTmpFolder($_plugin) {
		return self::$tmpFolder;
	}
}
class com_http {
	public static $actions = array();
	public static $reachable = true;
	public static $reads = 0;
	public static $actionsReachable = true;
	private $url;
	private $post = '';
	public function __construct($_url) {
		$this->url = $_url;
	}
	public function setPost($_post) {
		$this->post = $_post;
	}
	public function setHeader($_header) {
	}
	public function exec($_timeout = 2, $_retry = 3) {
		if (strpos($this->url, 'formiPhoneAppDirect') !== false || strpos($this->url, 'index.put.asp') !== false) {
			if (!self::$actionsReachable) {
				throw new Exception('connexion refusée');
			}
			self::$actions[] = $this->url;
			return '';
		}
		self::$reads++;
		if (!self::$reachable) {
			throw new Exception('connexion refusée');
		}
		if (strpos($this->url, 'AppCommand.xml') === false) {
			// Réponse des modèles récents à l'ancienne page d'état
			return '<html><head><title>301 Moved Permanently</title></head><body><hr></body></html>';
		}
		return file_get_contents(__DIR__ . '/fixtures/' . (strpos($this->post, 'GetRenameSource') !== false ? 'sources.xml' : 'status.xml'));
	}
}
class eqLogic {
	public static $all = array();
	public $config = array();
	public $cmds = array();
	private $cache = array();
	public static function byType($_type, $_onlyEnable = false) {
		return self::$all;
	}
	public function getId() {
		return 1;
	}
	public function getHumanName() {
		return '[Salon][Ampli]';
	}
	public function setCategory($_key, $_value) {
	}
	public function getConfiguration($_key = '', $_default = '') {
		return (isset($this->config[$_key]) && $this->config[$_key] !== '') ? $this->config[$_key] : $_default;
	}
	public function getCache($_key, $_default = '') {
		return isset($this->cache[$_key]) ? $this->cache[$_key] : $_default;
	}
	public function setCache($_key, $_value) {
		$this->cache[$_key] = $_value;
	}
	public function getCmd($_type = null, $_logicalId = null) {
		if ($_logicalId === null) {
			return array_values($this->cmds);
		}
		return isset($this->cmds[$_logicalId]) ? $this->cmds[$_logicalId] : null;
	}
	public function checkAndUpdateCmd($_logicalId, $_value) {
		if (isset($this->cmds[$_logicalId])) {
			$this->cmds[$_logicalId]->state = $_value;
		}
	}
}
class cmd {
	public static $eqLogic;
	public $state = null;
	private $data = array();
	public function __call($_method, $_args) {
		$key = substr($_method, 3);
		if (strpos($_method, 'set') === 0) {
			$this->data[$key] = ($key == 'Name') ? trim(cleanComponanteName($_args[0])) : $_args[0];
			return $this;
		}
		return isset($this->data[$key]) ? $this->data[$key] : null;
	}
	public function getId() {
		return 'id-' . $this->getLogicalId();
	}
	public function getEqLogic() {
		return self::$eqLogic;
	}
	public function execCmd() {
		return $this->state;
	}
	public function save() {
		// Contrainte de la base Jeedom : nom unique par équipement
		foreach (self::$eqLogic->cmds as $logicalId => $cmd) {
			if ((string) $logicalId !== (string) $this->getLogicalId() && mb_strtolower($cmd->getName()) == mb_strtolower($this->getName())) {
				throw new Exception('Nom de commande en double : ' . $this->getName());
			}
		}
		self::$eqLogic->cmds[$this->getLogicalId()] = $this;
	}
}
