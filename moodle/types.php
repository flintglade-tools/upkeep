<?php
// Print the folder of each plugin type.
define('CLI_SCRIPT', true);
require($argv[1] . '/config.php');
echo "\n" . json_encode(core_component::get_plugin_types()) . "\n";
