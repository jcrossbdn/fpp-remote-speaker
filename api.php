<?php
// fpp-remote-speaker API routes, served at /api/plugin/fpp-remote-speaker/...
// FPP loads this file on every /api request, so it only defines functions,
// all prefixed with the plugin name.

function getEndpointsfppremotespeaker()
{
    return array(
        array('method' => 'GET', 'endpoint' => 'status', 'callback' => 'fppremotespeaker_status'),
        array('method' => 'GET', 'endpoint' => 'history', 'callback' => 'fppremotespeaker_history'),
        array('method' => 'POST', 'endpoint' => 'history/clear', 'callback' => 'fppremotespeaker_history_clear'),
        array('method' => 'POST', 'endpoint' => 'press', 'callback' => 'fppremotespeaker_test_press'),
        array('method' => 'GET', 'endpoint' => 'serialports', 'callback' => 'fppremotespeaker_serialports'),
        array('method' => 'GET', 'endpoint' => 'show', 'callback' => 'fppremotespeaker_show'),
    );
}

function fppremotespeaker_datadir()
{
    global $settings;
    $media = isset($settings['mediaDirectory']) ? $settings['mediaDirectory'] : '/home/fpp/media';
    return $media . '/plugindata/fpp-remote-speaker';
}

// PID of the helper if it is running, else 0. Checks the command line so a
// recycled PID is not mistaken for the helper.
function fppremotespeaker_helper_pid()
{
    $pidFile = fppremotespeaker_datadir() . '/daemon.pid';
    $pid = is_readable($pidFile) ? intval(trim(@file_get_contents($pidFile))) : 0;
    if ($pid <= 0) {
        return 0;
    }
    $cmd = @file_get_contents("/proc/$pid/cmdline");
    return ($cmd !== false && strpos($cmd, 'remote_speaker.py') !== false) ? $pid : 0;
}

// GET /api/plugin/fpp-remote-speaker/status
function fppremotespeaker_status()
{
    $pid = fppremotespeaker_helper_pid();
    $state = null;
    $file = fppremotespeaker_datadir() . '/state.json';
    if ($pid && is_readable($file)) {
        $state = json_decode(@file_get_contents($file), true);
    }
    return json(array(
        'helperRunning' => $pid > 0,
        'serverTime' => time(),
        'state' => $state,
    ));
}

// GET /api/plugin/fpp-remote-speaker/history?limit=200
function fppremotespeaker_history()
{
    $dir = fppremotespeaker_datadir();
    $limit = isset($_GET['limit']) ? max(1, min(5000, intval($_GET['limit']))) : 200;

    $rows = array();
    $file = $dir . '/presses.jsonl';
    if (is_readable($file) && ($fh = @fopen($file, 'r'))) {
        flock($fh, LOCK_SH);
        while (($line = fgets($fh)) !== false) {
            $r = json_decode($line, true);
            if (is_array($r) && isset($r['t'])) {
                $rows[] = $r;
            }
        }
        flock($fh, LOCK_UN);
        fclose($fh);
    }
    $count = count($rows);
    $rows = array_reverse(array_slice($rows, -$limit));

    $totals = array();
    $tfile = $dir . '/totals.json';
    if (is_readable($tfile)) {
        $t = json_decode(@file_get_contents($tfile), true);
        if (is_array($t)) {
            $totals = $t;
        }
    }
    ksort($totals);

    return json(array('presses' => $rows, 'pressCount' => $count, 'totals' => $totals));
}

// POST /api/plugin/fpp-remote-speaker/history/clear
// The delete control for the press history. The helper keeps the daily
// totals in memory, so it is asked to clear them; if it is not running the
// files are removed here.
function fppremotespeaker_history_clear()
{
    $dir = fppremotespeaker_datadir();
    if (fppremotespeaker_helper_pid()) {
        $reqDir = $dir . '/requests';
        $name = sprintf('%s/%.6f-clear.json', $reqDir, microtime(true));
        $ok = @file_put_contents($name . '.tmp', json_encode(array('action' => 'clear', 'time' => microtime(true)))) !== false
            && @rename($name . '.tmp', $name);
        if (!$ok) {
            http_response_code(500);
            return json(array('status' => 'ERROR', 'message' => 'Could not ask the helper to clear the history (is ' . $reqDir . ' writable by fpp?)'));
        }
        return json(array('status' => 'OK', 'message' => 'History will be cleared within a second.'));
    }
    foreach (array('presses.jsonl', 'totals.json') as $f) {
        if (file_exists("$dir/$f") && !@unlink("$dir/$f")) {
            http_response_code(500);
            return json(array('status' => 'ERROR', 'message' => "Could not delete $dir/$f"));
        }
    }
    return json(array('status' => 'OK', 'message' => 'History cleared.'));
}

// POST /api/plugin/fpp-remote-speaker/press
// The page's Press Button: the same rules as the real button, but the helper
// does not record it in the press history or daily totals. (The real button
// uses the Remote Speaker - Button Press FPP command.)
function fppremotespeaker_test_press()
{
    if (!fppremotespeaker_helper_pid()) {
        http_response_code(503);
        return json(array('status' => 'ERROR', 'message' => 'The Remote Speaker helper is not running.'));
    }
    $reqDir = fppremotespeaker_datadir() . '/requests';
    $now = microtime(true);
    $name = sprintf('%s/%.6f-press.json', $reqDir, $now);
    $body = json_encode(array('action' => 'press', 'time' => $now, 'simulated' => true));
    if (@file_put_contents($name . '.tmp', $body) === false || !@rename($name . '.tmp', $name)) {
        http_response_code(500);
        return json(array('status' => 'ERROR', 'message' => 'Could not reach the helper (is ' . $reqDir . ' writable by fpp?)'));
    }
    return json(array('status' => 'OK', 'message' => 'Test press sent.'));
}

// GET /api/plugin/fpp-remote-speaker/serialports
// {label: value} for the Serial Port setting. Always includes the saved
// port, so an unplugged Arduino does not make the page pick another one.
function fppremotespeaker_serialports()
{
    $ports = array('-- Select the Arduino --' => '');
    $byIdTargets = array();
    foreach (glob('/dev/serial/by-id/*') ?: array() as $link) {
        $target = basename((string) @readlink($link));
        $byIdTargets[$target] = true;
        $label = preg_replace('/^usb-/', '', basename($link));
        $ports[$label . ($target ? " ($target)" : '')] = $link;
    }
    foreach (array_merge(glob('/dev/ttyACM*') ?: array(), glob('/dev/ttyUSB*') ?: array()) as $dev) {
        if (!isset($byIdTargets[basename($dev)])) {
            $ports[basename($dev)] = $dev;
        }
    }
    $saved = function_exists('ReadSettingFromFile') ? ReadSettingFromFile('RSSerialPort', 'fpp-remote-speaker') : false;
    if ($saved !== false && $saved !== '' && !in_array($saved, $ports, true)) {
        $ports[basename($saved) . ' (not connected)'] = $saved;
    }
    return json($ports);
}

// GET a local or LAN FPP's JSON API with a short timeout; null on failure.
function fppremotespeaker_get_json($url, $timeout)
{
    $ctx = stream_context_create(array('http' => array('timeout' => $timeout, 'ignore_errors' => false)));
    $raw = @file_get_contents($url, false, $ctx);
    if ($raw === false) {
        return null;
    }
    $data = json_decode($raw, true);
    return is_array($data) ? $data : null;
}

// GET /api/plugin/fpp-remote-speaker/show
// The status the page's Show card displays, from the same place the helper
// reads it: the master it found (or the override), else this FPP. The master
// is read here on the server, so the browser does not need to reach it.
function fppremotespeaker_show()
{
    $state = null;
    if (fppremotespeaker_helper_pid()) {
        $state = json_decode(@file_get_contents(fppremotespeaker_datadir() . '/state.json'), true);
    }
    $host = is_array($state) && isset($state['masterHost']) ? (string) $state['masterHost'] : '';
    $out = array(
        'source' => is_array($state) && isset($state['showSource']) ? $state['showSource'] : 'local',
        'host' => $host,
        'name' => is_array($state) && isset($state['masterName']) ? $state['masterName'] : '',
        'auto' => is_array($state) && !empty($state['masterAuto']),
        'localMode' => is_array($state) && isset($state['localMode']) ? $state['localMode'] : '',
        'status' => null,
    );
    if ($out['source'] === 'master' && preg_match('/^[A-Za-z0-9][A-Za-z0-9.-]{0,252}(:[0-9]{1,5})?$/', $host)) {
        $out['status'] = fppremotespeaker_get_json("http://$host/api/fppd/status", 1.5);
        if ($out['status'] === null) {
            $out['source'] = 'local-fallback';
        }
    }
    if ($out['status'] === null) {
        $out['status'] = fppremotespeaker_get_json('http://127.0.0.1/api/fppd/status', 2);
    }
    return json($out);
}
