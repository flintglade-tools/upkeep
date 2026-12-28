<?php
/* Test harness: signs every request in as the admin, records fatal errors, switches one plugin on at a time. */
$GLOBALS['scan_errs'] = array();
function scan_log($row){ file_put_contents('/scanlog/log.jsonl', json_encode($row, JSON_PARTIAL_OUTPUT_ON_ERROR)."\n", FILE_APPEND|LOCK_EX); }
set_error_handler(function($no,$msg,$file,$line){
  if (strpos($file,'/plugins/')!==false && strpos($file,'/plugins/woocommerce/')===false) $GLOBALS['scan_errs'][substr($msg,0,200)] = array($no,str_replace('/wordpress/wp-content/plugins/','',$file).':'.$line);
  return true; });
register_shutdown_function(function(){
  $e = error_get_last(); $fatal = null;
  if ($e && in_array($e['type'], array(E_ERROR,E_PARSE,E_CORE_ERROR,E_COMPILE_ERROR,E_USER_ERROR,E_RECOVERABLE_ERROR))) $fatal = substr($e['message'],0,900).' @ '.$e['file'].':'.$e['line'];
  $p = isset($_SERVER['HTTP_X_SCAN']) ? $_SERVER['HTTP_X_SCAN'] : '';
  if ($p) scan_log(array('p'=>$p,'u'=>$_SERVER['REQUEST_URI'],'fatal'=>$fatal,'errs'=>array_slice($GLOBALS['scan_errs'],0,8,true)));
});
if (!empty($_SERVER['HTTP_X_SCAN'])) {
  function auth_redirect(){}
  add_filter('determine_current_user', function(){ return 1; }, 99);
}
add_filter('pre_http_request', function(){ return new WP_Error('off','no network in the scan'); }, 1);
if (isset($_GET['scan_reset'])) {
  update_option('active_plugins', $_GET['scan_reset']==='wc' ? array('woocommerce/woocommerce.php') : array());
  echo 'reset'; $_SERVER['HTTP_X_SCAN']=''; exit;
}
add_action('init', function(){
  if (isset($_GET['scan_activate'])) {
    require_once ABSPATH.'wp-admin/includes/plugin.php';
    require_once ABSPATH.'wp-admin/includes/admin.php';
    ob_start(); $r = activate_plugin(wp_unslash($_GET['scan_activate'])); ob_end_clean();
    echo is_wp_error($r) ? 'ERR '.$r->get_error_message() : 'ok'; exit;
  }
}, 999);
add_action('admin_menu', function(){
  if (!isset($_GET['scan_menu'])) return;
  global $menu,$submenu; $o=array();
  foreach((array)$menu as $m) if(!empty($m[2])) $o[]=strpos($m[2],'.php')!==false?$m[2]:'admin.php?page='.$m[2];
  foreach((array)$submenu as $par=>$s) foreach($s as $m) if(!empty($m[2])) $o[]= strpos($m[2],'.php')!==false ? $m[2] : ((strpos($par,'.php')!==false ? $par.(strpos($par,'?')!==false?'&':'?') : 'admin.php?').'page='.$m[2]);
  echo json_encode(array_values(array_unique($o))); exit;
}, 99999);
