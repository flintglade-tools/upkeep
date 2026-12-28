<?php
// Read a plugin's version.php.
define('CLI_SCRIPT', true);
require($argv[2] . '/config.php');
$plugin = new stdClass();
$module = $plugin;
include($argv[1]);
$facts = array_intersect_key((array) $plugin, array_flip(['version', 'requires', 'release', 'maturity', 'supported', 'incompatible', 'dependencies', 'component']));
echo "\n" . json_encode($facts) . "\n";
