<?php
// Load what Moodle loads for an installed plugin: its settings page, its classes, and one instance if it is an activity or block.
define('CLI_SCRIPT', true);
require($argv[1] . '/config.php');
require_once($CFG->libdir . '/adminlib.php');
require_once($CFG->libdir . '/clilib.php');
// Libraries that pages normally load before a plugin's own classes.
foreach (['course/lib.php', 'course/moodleform_mod.php', 'group/lib.php', 'enrol/locallib.php', 'lib/formslib.php', 'lib/tablelib.php',
        'lib/gradelib.php', 'lib/completionlib.php', 'lib/questionlib.php', 'lib/blocklib.php', 'lib/filelib.php', 'lib/csvlib.class.php',
        'question/editlib.php', 'question/engine/lib.php', 'mod/quiz/locallib.php', 'grade/lib.php', 'grade/report/lib.php',
        'mod/assign/locallib.php', 'user/lib.php', 'user/profile/lib.php', 'backup/util/includes/backup_includes.php',
        'backup/util/includes/restore_includes.php', 'lib/portfoliolib.php', 'repository/lib.php', 'lib/authlib.php'] as $f) {
    if (file_exists("$CFG->dirroot/$f")) { try { require_once("$CFG->dirroot/$f"); } catch (Throwable $e) { } }
}
[$type, $name] = explode('_', $argv[2], 2);
$dir = core_component::get_component_directory($argv[2]);
\core\session\manager::set_user(get_admin());
$CFG->debug = E_ALL; $CFG->debugdisplay = 1; $CFG->debugdeveloper = true;
set_error_handler(function ($no, $msg, $file, $line) use ($dir) {
    if (str_starts_with($file, $dir)) { echo "NOTE $msg at $file:$line\n"; }
    return true;
});
function step(string $what, callable $do): void {
    try { ob_start(); $do(); $o = ob_get_clean(); if (preg_match_all('/NOTE .*|\+\+ .* \+\+/', $o, $m)) { echo implode("\n", array_unique($m[0])), "\n"; } }
    catch (Throwable $e) { ob_end_clean(); echo "ERROR $what: " . get_class($e) . ': ' . $e->getMessage() . ' at ' . $e->getFile() . ':' . $e->getLine() . "\n"; }
}
register_shutdown_function(function () { $e = error_get_last(); if ($e && $e['type'] & (E_ERROR | E_PARSE | E_COMPILE_ERROR | E_CORE_ERROR)) { while (ob_get_level()) { ob_end_clean(); } echo "Fatal: {$e['message']} at {$e['file']}:{$e['line']}\n"; } });
step('settings', function () { admin_get_root(true, true); });
foreach (['lib.php', 'locallib.php'] as $f) { if (file_exists("$dir/$f")) { step($f, function () use ($dir, $f) {
    global $CFG, $DB, $PAGE, $OUTPUT, $USER, $SITE, $COURSE, $SESSION;
    require_once("$dir/$f");
}); } }
$map = core_component::get_component_classes_in_namespace($argv[2], '') + array_filter(core_component::get_class_map() ?? [], fn($p) => str_starts_with((string) (is_array($p) ? '' : $p), $dir));
foreach (array_keys($map) as $class) {
    step("class $class", fn() => class_exists($class) || interface_exists($class) || trait_exists($class));
}
if (in_array($type, ['mod', 'block', 'enrol', 'format', 'qtype', 'filter'])) {
    step('course', function () use ($type, $name, $CFG, $dir) {
        global $DB;
        require_once($CFG->dirroot . '/course/lib.php');
        if ($type === 'qtype') { question_bank::get_qtype($name); return; }
        if ($type === 'enrol') { enrol_get_plugin($name)->get_name(); return; }
        if ($type === 'filter') { return; }
        $course = create_course((object) ['fullname' => 'T', 'shortname' => 'T' . time(), 'category' => 1, 'format' => $type === 'format' ? $name : 'topics', 'numsections' => 2]);
        if ($type === 'format') { course_get_format($course)->get_view_name(); }
        if ($type === 'block') {
            require_once($CFG->libdir . '/blocklib.php');
            $page = new moodle_page(); $page->set_course($course); $page->set_pagelayout('course'); $page->set_url('/course/view.php', ['id' => $course->id]);
            $b = block_instance($name, null, $page); if ($b) { $b->get_title(); }
        }
    });
}
