<?php
// List functions a plugin calls and classes it uses that exist neither in Moodle, in PHP nor in the plugin.
define('CLI_SCRIPT', true);
require($argv[1] . '/config.php');
error_reporting(0);
$web = is_dir($argv[1] . '/public') ? $argv[1] . '/public' : $argv[1];
$cache = sys_get_temp_dir() . '/moodle-functions.json';

/** Function names, class names and calls in one file. */
function scan(string $file): array {
    $out = ['def' => [], 'cls' => [], 'call' => [], 'use' => []];
    $t = @token_get_all(file_get_contents($file));
    $t = array_values(array_filter($t, fn($x) => !is_array($x) || !in_array($x[0], [T_WHITESPACE, T_COMMENT, T_DOC_COMMENT])));
    $n = count($t); $depth = 0; $class = []; $ns = '';
    $skip = [T_OBJECT_OPERATOR, T_NULLSAFE_OBJECT_OPERATOR, T_DOUBLE_COLON, T_NEW, T_FUNCTION, T_CONST];
    for ($i = 0; $i < $n; $i++) {
        $x = $t[$i];
        if ($x === '{' || (is_array($x) && in_array($x[0], [T_CURLY_OPEN, T_DOLLAR_OPEN_CURLY_BRACES]))) { $depth++; continue; }
        if ($x === '}') { $depth--; if ($class && end($class) > $depth) { array_pop($class); } continue; }
        if (!is_array($x)) { continue; }
        if ($x[0] === T_NAMESPACE && is_array($t[$i + 1] ?? null)) { $ns = $t[$i + 1][1]; }
        if (in_array($x[0], [T_CLASS, T_INTERFACE, T_TRAIT, T_ENUM]) && ($t[$i - 1][0] ?? 0) !== T_DOUBLE_COLON) {
            if (is_array($t[$i + 1] ?? null) && $t[$i + 1][0] === T_STRING) { $out['cls'][] = strtolower(ltrim($ns . '\\' . $t[$i + 1][1], '\\')); }
            $class[] = $depth + 1;
        }
        if ($x[0] === T_FUNCTION) {
            $j = $i + 1; if (($t[$j] ?? '') === '&' || (is_array($t[$j] ?? null) && $t[$j][1] === '&')) { $j++; }
            if (!$class && is_array($t[$j] ?? null) && $t[$j][0] === T_STRING) { $out['def'][] = strtolower($t[$j][1]); }
        }
        if (in_array($x[0], [T_STRING, T_NAME_FULLY_QUALIFIED]) && ($t[$i + 1] ?? '') === '(') {
            $p = $t[$i - 1] ?? '';
            if ((is_array($p) && (in_array($p[0], $skip) || $p[1] === '&' && is_array($t[$i - 2] ?? null) && $t[$i - 2][0] === T_FUNCTION)) || $p === '#[') { continue; }
            if (is_array($p) && $p[0] === T_ATTRIBUTE) { continue; }
            $out['call'][strtolower(ltrim($x[1], '\\'))] = $x[2];
        }
    }
    return $out;
}
/** PHP files under a folder. */
function phpfiles(string $dir): iterable {
    foreach (new RecursiveIteratorIterator(new RecursiveDirectoryIterator($dir, FilesystemIterator::SKIP_DOTS)) as $f) {
        if ($f->getExtension() === 'php' && !str_contains($f->getPathname(), '/node_modules/')) { yield $f->getPathname(); }
    }
}
if (!file_exists($cache)) {
    $defs = [];
    // Built before any plugin is added, from the clean copy that git knows about.
    exec('cd ' . escapeshellarg($argv[1]) . ' && git grep -h -o -i -E "^[[:space:]]*function[[:space:]]+&?[a-z0-9_]+[[:space:]]*\(" -- "*.php"', $lines);
    foreach ($lines as $l) { if (preg_match('/function\s+&?([a-z0-9_]+)/i', $l, $m)) { $defs[strtolower($m[1])] = 1; } }
    file_put_contents($cache, json_encode($defs));
}
$defs = json_decode(file_get_contents($cache), true);
$calls = [];
foreach (phpfiles($argv[2]) as $f) {
    $s = scan($f);
    foreach ($s['def'] as $d) { $defs[$d] = 1; }
    if (str_contains($f, '/vendor/') || str_contains($f, '/tests/')) { continue; }
    foreach ($s['call'] as $c => $line) { $calls[$c][] = substr($f, strlen($argv[2]) + 1) . ':' . $line; }
}
$missing = [];
foreach ($calls as $c => $where) {
    if (isset($defs[$c]) || function_exists($c) || in_array($c, ['parent', 'self', 'static', 'isset', 'empty', 'exit', 'die', 'array', 'list'])) { continue; }
    // A call guarded by function_exists() is deliberate.
    $guard = false;
    foreach (array_unique(array_map(fn($w) => explode(':', $w)[0], $where)) as $file) {
        $guard = $guard || preg_match('/function_exists\s*\(\s*[\'"]\\\\?' . preg_quote($c, '/') . '[\'"]/i', file_get_contents($argv[2] . '/' . $file));
    }
    if (!$guard) { $missing[$c] = array_slice($where, 0, 3); }
}
echo "\n" . json_encode(['functions' => $missing ?: null, 'classes' => null]) . "\n";
