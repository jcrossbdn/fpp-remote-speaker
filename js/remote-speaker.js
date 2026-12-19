/* fpp-remote-speaker page script. Loaded by FPP's plugin.php on this
 * plugin's pages; does nothing unless #rsApp is on the page. */
(function ($) {
    'use strict';

    var PLUGIN = 'fpp-remote-speaker';
    var API = 'api/plugin/' + PLUGIN;
    var RX_MAX = 15;
    var DEFAULT_WINDOWS = [
        { start: '17:00', end: '22:00', volume: 95 },
        { start: '22:00', end: '00:00', volume: 60 }
    ];
    var RESULT_LABELS = {
        'started': ['Speaker turned on', 'text-bg-success'],
        'ignored-already-on': ['Already on', 'text-bg-secondary'],
        'ignored-show-idle': ['Show not playing', 'text-bg-secondary'],
        'ignored-outside-schedule': ['Outside allowed times', 'text-bg-secondary'],
        'ignored-disabled': ['Button disabled', 'text-bg-secondary'],
        'missed-helper-not-running': ['Missed: helper not running', 'text-bg-warning'],
        'recorded': ['Donation', 'text-bg-info']
    };

    var clockSkew = 0;          // server time - browser time, in seconds
    var savedWindows = [];
    var editWindows = [];
    var historyTimer = null;
    var lastState = null;
    var runningEffects = null;  // names from FPP's /api/fppd/effects, or null if unknown

    function esc(s) {
        return $('<div>').text(s === undefined || s === null ? '' : String(s)).html();
    }
    function nowServer() { return Date.now() / 1000 + clockSkew; }
    function fmtDuration(sec) {
        sec = Math.max(0, Math.round(sec));
        var m = Math.floor(sec / 60), s = sec % 60;
        return m + ':' + (s < 10 ? '0' : '') + s;
    }
    function fmtTime(t) {
        return new Date(t * 1000).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
    }
    function fmtDateTime(t) {
        var d = new Date(t * 1000);
        return d.toLocaleDateString([], { weekday: 'short', month: 'short', day: 'numeric' }) + ' ' +
            d.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit', second: '2-digit' });
    }
    function pad2(n) { return ('0' + n).slice(-2); }
    function toMinutes(hhmm) {
        var m = /^(\d{1,2}):(\d{2})$/.exec(String(hhmm || '').trim());
        if (!m) { return null; }
        var h = +m[1], mm = +m[2];
        if (h > 24 || mm > 59 || (h === 24 && mm)) { return null; }
        return (h * 60 + mm) % 1440;
    }
    function fromMinutes(m) { m = ((m % 1440) + 1440) % 1440; return pad2(Math.floor(m / 60)) + ':' + pad2(m % 60); }
    // Same mapping as plugin v1 and the helper: floor(pct * 15 / 100).
    function rxLevel(pct) { return Math.floor(pct * RX_MAX / 100); }
    function dayKey(d) { return d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate()); }
    function setting(name, dflt) {
        return (typeof pluginSettings !== 'undefined' && pluginSettings[name] !== undefined && pluginSettings[name] !== '')
            ? pluginSettings[name] : dflt;
    }

    function runCommand(name, args, okText) {
        return $.ajax({
            url: 'api/command',
            method: 'POST',
            contentType: 'application/json',
            data: JSON.stringify({ command: name, args: args || [] }),
            timeout: 10000
        }).done(function () {
            if (okText) { $.jGrowl(okText, { themeState: 'success' }); }
            setTimeout(refreshStatus, 600);
        }).fail(function (xhr) {
            $.jGrowl('"' + name + '" failed: ' + (xhr.responseText || xhr.statusText || 'no response'), { themeState: 'danger' });
        });
    }

    // ------------------------------------------------------------------ tabs

    function showTab(tab) {
        var btn = document.getElementById('rsTab-' + tab);
        if (!btn) { return; }
        if (window.bootstrap && bootstrap.Tab) {
            bootstrap.Tab.getOrCreateInstance(btn).show();
        } else {
            $(btn).trigger('click');
        }
    }

    function onTabShown(tab) {
        try {
            var url = new URL(window.location.href);
            url.searchParams.set('tab', tab);
            window.history.replaceState(null, '', url.toString());
        } catch (e) { /* the tab still works without updating the URL */ }
        if (historyTimer) { clearInterval(historyTimer); historyTimer = null; }
        if (tab === 'activity') {
            loadHistory();
            historyTimer = setInterval(function () { if (!document.hidden) { loadHistory(); } }, 30000);
        }
    }

    // ---------------------------------------------------------------- status

    function refreshStatus() {
        $.getJSON(API + '/status').done(function (rs) {
            clockSkew = rs.serverTime - Date.now() / 1000;
            $('#rsHelperAlert').toggleClass('d-none', !!rs.helperRunning);
            var st = rs.helperRunning ? rs.state : null;
            lastState = st;
            renderSpeaker(st);
            renderWindow(st);
            renderReceiver(st);
            renderLastPress(st);
            renderEffect();
        }).fail(function () {
            $('#rsSpeakerState').text('Unknown');
            $('#rsSpeakerDetail').text('Could not reach the plugin API.');
        });
        // What is really running on this FPP, whoever started it.
        $.getJSON('api/fppd/effects').done(function (r) {
            runningEffects = $.map((r && r.runningEffects) || [], function (e) { return effectKey(e.name); });
        }).fail(function () {
            runningEffects = null;
        }).always(renderEffect);
        $.getJSON(API + '/show').done(renderShow).fail(function () {
            $('#rsShowState').text('FPP not responding');
            $('#rsShowSong, #rsShowTimes').text('');
            $('#rsShowProgressWrap').addClass('d-none');
        });
    }

    function renderSpeaker(st) {
        var $card = $('#rsSpeakerCard'), $icon = $('#rsSpeakerIcon');
        $card.removeClass('border-success border-secondary');
        if (!st) {
            $('#rsSpeakerState').text('Unknown');
            $('#rsSpeakerDetail').text('Helper not running.');
            $icon.html('<i class="fas fa-circle-question text-body-secondary"></i>');
            return;
        }
        var detail;
        if (st.speakerOn) {
            $card.addClass('border-success');
            $icon.html('<i class="fas fa-volume-high text-success"></i>');
            $('#rsSpeakerState').html('On <span class="fs-6 text-body-secondary">' + esc(st.volume) + '% (level ' +
                rxLevel(st.volume) + '/' + RX_MAX + ')</span>');
            if (st.mode === 'show') {
                detail = 'Stays on until the show stops (override)';
            } else if (st.mode === 'songs') {
                if (st.songsPlayed < 1) {
                    detail = 'Finishing this song (bonus), then ' + st.songsLimit + ' more';
                } else {
                    detail = 'Song ' + st.songsPlayed + ' of ' + st.songsLimit +
                        (st.songsPlayed >= st.songsLimit ? '; turns off when the next sequence starts' : '');
                }
                if (st.ignoreShorter > 0) {
                    detail += ' (sequences under ' + fmtDuration(st.ignoreShorter) + ' not counted)';
                }
            } else {
                detail = (st.mode === 'test' ? 'Test: ' : '') + 'turns off in ' + fmtDuration(st.offAt ? st.offAt - nowServer() : 0);
            }
        } else {
            $card.addClass('border-secondary');
            $icon.html('<i class="fas fa-volume-xmark text-body-secondary"></i>');
            $('#rsSpeakerState').text('Off');
            detail = st.lastOffReason && st.lastOffReason !== 'startup'
                ? 'Last turned off: ' + st.lastOffReason : 'Waiting for a button press';
            if (!st.enabled) { detail = 'The button is disabled in Settings'; }
        }
        $('#rsSpeakerDetail').text(detail);
    }

    function renderShow(r) {
        var fs = r.status || {};
        var $src = $('#rsShowSource');
        var who = esc(r.name ? r.name + ' (' + r.host + ')' : r.host);
        if (r.source === 'master') {
            $src.html('<i class="fas fa-tower-broadcast text-success"></i> From the master ' + who +
                (r.auto ? ', found through MultiSync' : ' (override in Settings)'));
        } else if (r.source === 'local-fallback') {
            $src.html('<i class="fas fa-triangle-exclamation text-warning"></i> Master ' + who +
                ' is not responding; using this FPP\'s own status');
        } else if (r.localMode === 'remote') {
            $src.html('<i class="fas fa-hourglass-half text-body-secondary"></i> <span class="text-body-secondary">Waiting to hear ' +
                'from the master; it is found the first time it plays. Using this FPP\'s own status until then.</span>');
        } else {
            $src.html('<span class="text-body-secondary">From this FPP' + (r.localMode ? ' (' + esc(r.localMode) + ' mode)' : '') + '</span>');
        }
        if (!r.status) {
            $('#rsShowState').text('FPP not responding');
            $('#rsShowSong, #rsShowTimes').text('');
            $('#rsShowProgressWrap').addClass('d-none');
            return;
        }
        var seq = fs.current_sequence || '', song = fs.current_song || '';
        var playing = String(fs.status_name || '').indexOf('playing') === 0 && (seq || song);
        $('#rsShowState').html(playing
            ? '<i class="fas fa-circle-play text-success"></i> Playing'
            : '<i class="fas fa-circle-stop text-body-secondary"></i> Not playing');
        $('#rsShowSong').text(playing ? (song || seq) : (fs.mode_name ? 'FPP mode: ' + fs.mode_name : ''));
        var el = +fs.seconds_elapsed || 0, rem = +fs.seconds_remaining || 0;
        if (playing && el + rem > 0) {
            $('#rsShowProgressWrap').removeClass('d-none');
            $('#rsShowProgress').css('width', (100 * el / (el + rem)).toFixed(1) + '%');
            $('#rsShowTimes').text(fmtDuration(el) + ' played, ' + fmtDuration(rem) + ' left');
        } else {
            $('#rsShowProgressWrap').addClass('d-none');
            $('#rsShowTimes').text('');
        }
    }

    // The helper decides the allowed times by the FPP's own clock and time
    // zone, so "now" on the page is the FPP's time, not the browser's.
    function browserOffset() { return -new Date().getTimezoneOffset() * 60; }
    function fppOffset() {
        return (lastState && typeof lastState.utcOffset === 'number') ? lastState.utcOffset : browserOffset();
    }
    function fppMinutes() {
        var m = Math.floor((nowServer() + fppOffset()) / 60);
        return ((m % 1440) + 1440) % 1440;
    }
    function fmtOffset(sec) {
        var sign = sec < 0 ? '-' : '+', a = Math.abs(sec);
        return 'UTC' + sign + Math.floor(a / 3600) + (a % 3600 ? ':' + pad2(Math.floor(a % 3600 / 60)) : '');
    }

    function nextWindowStart(windows) {
        var now = fppMinutes(), best = null;
        windows.forEach(function (w) {
            var s = toMinutes(w.start);
            if (s === null) { return; }
            var wait = (s - now + 1440) % 1440;
            if (best === null || wait < best.wait) { best = { wait: wait, w: w }; }
        });
        return best;
    }

    function renderWindow(st) {
        if (st && st.window) {
            $('#rsWindowState').html('<i class="fas fa-circle-check text-success"></i> Button allowed');
            $('#rsWindowDetail').text(st.window.start + '–' + st.window.end + ' at ' + st.window.volume + '%');
        } else {
            $('#rsWindowState').html('<i class="fas fa-moon text-body-secondary"></i> Outside allowed times');
            var n = nextWindowStart(savedWindows);
            $('#rsWindowDetail').text(n ? 'Next window starts at ' + n.w.start : 'No windows set: add one on the Schedule tab');
        }
        drawTimeline($('#rsStatusTimeline'), savedWindows, true);

        var $clock = $('#rsFppClock');
        if (!st || typeof st.utcOffset !== 'number') { $clock.empty(); return; }
        var zone = (st.tzName ? st.tzName + ', ' : '') + fmtOffset(st.utcOffset);
        if (st.utcOffset !== browserOffset()) {
            $clock.html('<div class="alert alert-warning py-1 px-2 mb-0 mt-2 small"><i class="fas fa-clock"></i> ' +
                'This FPP\'s clock says <strong>' + fromMinutes(fppMinutes()) + '</strong> (' + esc(zone) + '), ' +
                'but your browser is on ' + esc(fmtOffset(browserOffset())) + '. The allowed times follow the FPP\'s ' +
                'clock. If its time zone is wrong, set it in FPP Settings, then restart FPPD.</div>');
        } else {
            $clock.html('<span class="text-body-secondary">FPP time ' + fromMinutes(fppMinutes()) + ' (' + esc(zone) + ')</span>');
        }
    }

    function renderReceiver(st) {
        var rx = st && st.receiver;
        var $lvl = $('#rsRxLevel').empty();
        if (!rx) { $('#rsRxState').text('Unknown'); $('#rsRxDetail').text(''); return; }
        if (!rx.enabled) {
            $('#rsRxState').html('<i class="fas fa-toggle-off text-body-secondary"></i> Not controlled');
            $('#rsRxDetail').text('Receiver control is off in Settings.');
            return;
        }
        if (rx.connected) {
            $('#rsRxState').html('<i class="fas fa-plug-circle-check text-success"></i> Connected');
            $('#rsRxDetail').text(rx.port);
        } else {
            $('#rsRxState').html('<i class="fas fa-plug-circle-xmark text-danger"></i> Not connected');
            $('#rsRxDetail').text(rx.error || rx.port || '');
        }
        var details = [];
        if (rx.station) {
            details.push('Tuned to <strong>' + esc(rx.station) + '</strong>' + (rx.tuneSent ? ' (sent ' + esc(rx.tuneSent) + ')' : ''));
        } else if (rx.tuneSent) {
            details.push('Sent ' + esc(rx.tuneSent) + ', no reply from the sketch yet');
        }
        if (rx.connected) {
            var conf = (rx.level === null || rx.level === undefined) ? '?' : rx.level;
            details.push('Volume ' + esc(conf) + '/' + RX_MAX + ' confirmed' +
                (rx.wanted !== undefined && rx.wanted !== rx.level ? ' (sending v' + esc(rx.wanted) + ')' : ''));
        }
        if (details.length) {
            $('#rsRxDetail').append($('<div class="mt-1">').html(details.join('<br>')));
        }
        var level = (rx.level === null || rx.level === undefined) ? 0 : rx.level;
        for (var i = 1; i <= RX_MAX; i++) {
            $lvl.append($('<span>').toggleClass('on', i <= level));
        }
        $lvl.attr('title', 'Receiver volume ' + level + ' of ' + RX_MAX);
    }

    function renderLastPress(st) {
        var p = st && st.lastPress;
        if (!p) { $('#rsLastPress').text('None since the helper started'); return; }
        var lab = RESULT_LABELS[p.result] || [p.result, 'text-bg-secondary'];
        $('#rsLastPress').html(esc(fmtTime(p.t)) + ' <span class="badge ' + lab[1] + '">' + esc(lab[0]) + '</span>' +
            (p.simulated ? ' <span class="small text-body-secondary">(test from this page, not recorded)</span>' : ''));
    }

    function effectKey(name) { return String(name || '').replace(/\.eseq$/i, ''); }

    function renderEffect() {
        var st = lastState;
        // The Settings tab saves on change, so prefer its current value.
        var $sel = $('#RSButtonEffect');
        var name = effectKey($sel.length ? $sel.val() : setting('RSButtonEffect', ''));
        var $out = $('#rsEffectState');
        if (!name) { $out.text('No button-ready effect set'); return; }
        var running = runningEffects ? runningEffects.indexOf(name) >= 0 : !!(st && st.buttonEffect);
        if (running) {
            $out.html('<i class="fas fa-lightbulb text-warning"></i> On: <strong>' + esc(name) + '</strong> is running' +
                (st && !st.buttonEffect ? ' <span class="small text-body-secondary">(started outside this plugin)</span>' : ''));
            return;
        }
        var why = !st ? 'helper not running' : (st.speakerOn ? 'speaker is on' : (!st.showPlaying ? 'show not playing' :
            (!st.enabled ? 'button disabled' : (!st.window ? 'outside allowed times' : 'starting'))));
        $out.html('<i class="far fa-lightbulb text-body-secondary"></i> Off: ' + esc(name) + ' is not running (' + why + ')');
    }

    // -------------------------------------------------------------- timeline

    function drawTimeline($el, windows, markNow) {
        $el.empty();
        windows.forEach(function (w) {
            var s = toMinutes(w.start), e = toMinutes(w.end);
            if (s === null || e === null) { return; }
            var spans = s === e ? [[0, 1440]] : (s < e ? [[s, e]] : [[s, 1440], [0, e]]);
            spans.forEach(function (sp) {
                $('<div class="rs-seg">')
                    .css({ left: (sp[0] / 14.4) + '%', width: ((sp[1] - sp[0]) / 14.4) + '%', opacity: 0.35 + 0.65 * (w.volume / 100) })
                    .attr('title', w.start + '–' + w.end + ' at ' + w.volume + '%')
                    .text(sp[1] - sp[0] >= 120 ? w.volume + '%' : '')
                    .appendTo($el);
            });
        });
        if (markNow) {
            $('<div class="rs-now">').css('left', (fppMinutes() / 14.4) + '%')
                .attr('title', 'Now on this FPP: ' + fromMinutes(fppMinutes())).appendTo($el);
        }
    }

    // -------------------------------------------------------------- schedule

    // Saved as "17:00-22:00@95,22:00-00:00@60": FPP before 10 wraps plugin
    // settings in double quotes, so the value must not contain any.
    function parseSchedule(raw) {
        if (raw === null || raw === undefined) { return null; }
        if (typeof raw !== 'string') { raw = String(raw); }
        raw = raw.trim();
        if (raw.charAt(0) === '{' || raw.charAt(0) === '[') {
            try {
                var v = JSON.parse(raw);
                return Array.isArray(v) ? v : (v && v.windows) || null;
            } catch (e) { return null; }
        }
        return raw.split(',').map(function (p) { return p.trim(); }).filter(Boolean).map(function (p) {
            var at = p.split('@'), se = at[0].split('-');
            return { start: se[0] || '', end: se[1] || '', volume: at[1] || 0 };
        });
    }
    function formatSchedule(list) {
        return list.map(function (w) { return w.start + '-' + w.end + '@' + w.volume; }).join(',');
    }

    function loadSchedule() {
        var list = parseSchedule(setting('RSVolumeSchedule', null));
        if (!Array.isArray(list)) { list = DEFAULT_WINDOWS; }
        savedWindows = list.map(function (w) {
            var s = toMinutes(w.start), e = toMinutes(w.end);
            return {
                start: s === null ? String(w.start) : fromMinutes(s),
                end: e === null ? String(w.end) : fromMinutes(e),
                volume: Math.max(0, Math.min(100, parseInt(w.volume, 10) || 0))
            };
        });
        editWindows = JSON.parse(JSON.stringify(savedWindows));
        renderScheduleEditor();
    }

    function scheduleDirty() { return JSON.stringify(editWindows) !== JSON.stringify(savedWindows); }

    function volumeLabel(v) { return v + '% · level ' + rxLevel(v) + '/' + RX_MAX; }

    function renderScheduleEditor() {
        var $list = $('#rsWindows').empty();
        if (!editWindows.length) {
            $list.append('<div class="text-body-secondary fst-italic p-2 border rounded">No windows: the button will never turn the speaker on.</div>');
        }
        editWindows.forEach(function (w, i) {
            var row = $(
                '<div class="rs-window border rounded p-2">' +
                '<div class="row g-2 align-items-end">' +
                '<div class="col-6 col-md-2"><label class="form-label small mb-0" for="rsWS' + i + '">From</label>' +
                '<input type="time" class="form-control rs-w-start" id="rsWS' + i + '"></div>' +
                '<div class="col-6 col-md-2"><label class="form-label small mb-0" for="rsWE' + i + '">Until</label>' +
                '<input type="time" class="form-control rs-w-end" id="rsWE' + i + '"></div>' +
                '<div class="col-12 col-md"><label class="form-label small mb-0" for="rsWV' + i + '">Volume <span class="rs-w-vlabel fw-semibold"></span></label>' +
                '<input type="range" class="form-range rs-w-vol" min="0" max="100" step="1" id="rsWV' + i + '"></div>' +
                '<div class="col-auto ms-auto d-flex gap-1">' +
                '<button type="button" class="btn btn-outline-secondary rs-w-up" title="Move up" aria-label="Move up"' + (i === 0 ? ' disabled' : '') + '><i class="fas fa-arrow-up"></i></button>' +
                '<button type="button" class="btn btn-outline-secondary rs-w-down" title="Move down" aria-label="Move down"' + (i === editWindows.length - 1 ? ' disabled' : '') + '><i class="fas fa-arrow-down"></i></button>' +
                '<button type="button" class="btn btn-outline-danger rs-w-del" title="Delete window" aria-label="Delete window"><i class="fas fa-trash"></i></button>' +
                '</div></div></div>');
            row.find('.rs-w-start').val(w.start);
            row.find('.rs-w-end').val(w.end);
            row.find('.rs-w-vol').val(w.volume);
            row.find('.rs-w-vlabel').text(volumeLabel(w.volume));
            row.data('idx', i);
            $list.append(row);
        });
        validateSchedule();
    }

    function validateSchedule() {
        var msgs = [], bad = false;
        editWindows.forEach(function (w, i) {
            var s = toMinutes(w.start), e = toMinutes(w.end);
            if (s === null || e === null) {
                msgs.push(['danger', 'Window ' + (i + 1) + ' needs a start and an end time.']);
                bad = true;
            } else if (s === e) {
                msgs.push(['info', 'Window ' + (i + 1) + ' starts and ends at ' + w.start + ', so it covers the whole day.']);
            }
        });
        if (!bad) {
            var owner = [], reported = {};
            editWindows.forEach(function (w, i) {
                var s = toMinutes(w.start), e = toMinutes(w.end);
                for (var m = 0; m < 1440; m++) {
                    var inside = s === e || (s < e ? (m >= s && m < e) : (m >= s || m < e));
                    if (!inside) { continue; }
                    if (owner[m] === undefined) {
                        owner[m] = i;
                    } else if (owner[m] !== i && !reported[owner[m] + '-' + i]) {
                        reported[owner[m] + '-' + i] = true;
                        msgs.push(['warning', 'Windows ' + (owner[m] + 1) + ' and ' + (i + 1) +
                            ' overlap; window ' + (owner[m] + 1) + ' wins where they do.']);
                    }
                }
            });
        }
        $('#rsScheduleWarnings').html(msgs.map(function (m) {
            return '<div class="alert alert-' + m[0] + ' py-1 px-2 mb-1 small">' + esc(m[1]) + '</div>';
        }).join(''));
        drawTimeline($('#rsScheduleTimeline'), bad ? [] : editWindows, false);
        var dirty = scheduleDirty();
        $('#rsSaveSchedule').prop('disabled', bad || !dirty);
        $('#rsRevertSchedule').prop('disabled', !dirty);
        return !bad;
    }

    function saveSchedule() {
        if (!validateSchedule()) { return; }
        var value = formatSchedule(editWindows);
        var $btn = $('#rsSaveSchedule').prop('disabled', true);
        SetPluginSetting(PLUGIN, 'RSVolumeSchedule', value, 0, 0, null, function () {
            pluginSettings.RSVolumeSchedule = value;
            savedWindows = JSON.parse(JSON.stringify(editWindows));
            validateSchedule();
            $.jGrowl('Schedule saved', { themeState: 'success' });
            refreshStatus();
        }, function () {
            $btn.prop('disabled', false);
            $.jGrowl('Could not save the schedule', { themeState: 'danger' });
        });
    }

    // -------------------------------------------------------------- activity

    function loadHistory() {
        $.getJSON(API + '/history', { limit: 300 }).done(renderHistory).fail(function () {
            $('#rsHistoryBody').html('<tr><td colspan="3" class="text-danger">Could not load the history.</td></tr>');
        });
    }

    function renderHistory(h) {
        var days = setting('RSHistoryDays', 30);
        $('#rsRetention').text('Each press is kept for ' + days + ' day' + (days == 1 ? '' : 's') +
            ', then deleted automatically. Daily totals are kept for a year. ' +
            h.pressCount + ' press record' + (h.pressCount == 1 ? '' : 's') + ' stored.');

        var rows = h.presses || [];
        if (!rows.length) {
            $('#rsHistoryBody').html('<tr><td colspan="3" class="text-body-secondary">No presses recorded.</td></tr>');
        } else {
            $('#rsHistoryBody').html(rows.map(function (r) {
                var lab = r.kind === 'donation' ? RESULT_LABELS.recorded : (RESULT_LABELS[r.result] || [r.result, 'text-bg-secondary']);
                return '<tr><td>' + esc(fmtDateTime(r.t)) + '</td>' +
                    '<td><span class="badge text-wrap ' + lab[1] + '">' + esc(lab[0]) + '</span></td>' +
                    '<td class="d-none d-md-table-cell small text-break">' + esc(r.song || '') + '</td></tr>';
            }).join(''));
        }

        var totals = h.totals || {};
        var today = new Date(nowServer() * 1000);
        function tot(key) { return totals[key] || {}; }
        function sumDays(n, field) {
            var s = 0;
            for (var i = 0; i < n; i++) {
                var d = new Date(today);
                d.setDate(d.getDate() - i);
                s += tot(dayKey(d))[field] || 0;
            }
            return s;
        }
        var t0 = tot(dayKey(today));
        $('#rsStatToday').text(t0.presses || 0);
        $('#rsStatTodaySub').text((t0.started || 0) + ' turned it on');
        $('#rsStatWeek').text(sumDays(7, 'presses'));
        $('#rsStatWeekSub').text(sumDays(7, 'started') + ' turned it on');
        var year = 0, yearOn = 0, best = null;
        Object.keys(totals).forEach(function (k) {
            year += totals[k].presses || 0;
            yearOn += totals[k].started || 0;
            if (best === null || (totals[k].presses || 0) > (totals[best].presses || 0)) { best = k; }
        });
        $('#rsStatYear').text(year);
        $('#rsStatYearSub').text(yearOn + ' turned it on');
        if (best !== null && totals[best].presses) {
            $('#rsStatBest').text(totals[best].presses);
            $('#rsStatBestSub').text(new Date(best + 'T12:00:00').toLocaleDateString([], { weekday: 'short', month: 'short', day: 'numeric', year: 'numeric' }));
        } else {
            $('#rsStatBest').text('–');
            $('#rsStatBestSub').text('');
        }

        var series = [], max = 1;
        for (var i = 29; i >= 0; i--) {
            var d = new Date(today);
            d.setDate(d.getDate() - i);
            var t = tot(dayKey(d));
            var on = t.started || 0, ign = Math.max(0, (t.presses || 0) - on);
            series.push({ d: d, on: on, ign: ign });
            max = Math.max(max, on + ign);
        }
        var $c = $('#rsChart').empty();
        series.forEach(function (p) {
            var label = p.d.toLocaleDateString([], { month: 'short', day: 'numeric' }) + ': ' +
                (p.on + p.ign) + ' presses, ' + p.on + ' turned the speaker on';
            var col = $('<div class="rs-col">').attr('title', label).attr('aria-label', label);
            $('<div class="rs-bar bg-secondary">').css('height', (100 * p.ign / max) + '%').appendTo(col);
            $('<div class="rs-bar bg-success">').css('height', (100 * p.on / max) + '%').appendTo(col);
            $c.append(col);
        });
        var fmt = { month: 'short', day: 'numeric' };
        $('#rsChartScale').html('<span>' + esc(series[0].d.toLocaleDateString([], fmt)) + '</span><span>max ' + max +
            ' per day</span><span>' + esc(series[series.length - 1].d.toLocaleDateString([], fmt)) + '</span>');
    }

    function clearHistory() {
        if (!window.confirm('Delete all recorded button presses and daily totals? This cannot be undone.')) { return; }
        $.ajax({ url: API + '/history/clear', method: 'POST', timeout: 10000 }).done(function (r) {
            $.jGrowl(r.message || 'History deleted', { themeState: 'success' });
            setTimeout(loadHistory, 1500);
        }).fail(function (xhr) {
            var msg = (xhr.responseJSON && xhr.responseJSON.message) || xhr.statusText;
            $.jGrowl('Could not delete the history: ' + msg, { themeState: 'danger' });
        });
    }

    // ------------------------------------------------------- tuning preview

    // Same rules as the helper: dial format (104.1), or 1041 / 10410.
    function parseDialMhz(text) {
        var v = parseFloat(String(text || '').toLowerCase().replace('mhz', '').replace('fm', '').trim());
        if (isNaN(v)) { return null; }
        var scales = [1, 10, 100];
        for (var i = 0; i < scales.length; i++) {
            var mhz = v / scales[i];
            if (mhz >= 76 && mhz <= 108) { return Math.round(mhz * 100) / 100; }
        }
        return null;
    }

    function updateTunePreview() {
        var $in = $('#RSTuneFreq');
        if (!$in.length) { return; }
        var $p = $('#rsTunePreview');
        if (!$p.length) { $p = $('<div id="rsTunePreview" class="small mt-1"></div>').insertAfter($in); }
        var raw = $in.val();
        if (!String(raw || '').trim()) { $p.html('<span class="text-body-secondary">Not tuning: the receiver stays on the sketch\'s start-up station.</span>'); return; }
        var mhz = parseDialMhz(raw);
        if (mhz === null) { $p.html('<span class="text-danger">Not an FM frequency. Enter it as on a dial, e.g. 104.1</span>'); return; }
        var step = ($('#RSFreqUnits').val() || setting('RSFreqUnits', '10')) === '100' ? 100 : 10;
        $p.html('<span class="text-body-secondary">' + mhz.toFixed(1) + ' MHz &rarr; sends <code>f' + Math.round(mhz * 1000 / step) + '</code></span>');
    }

    // ------------------------------------------------------------------ init

    $(function () {
        var $app = $('#rsApp');
        if (!$app.length) { return; }

        $('.rs-tabs button[data-bs-toggle="tab"]').on('shown.bs.tab', function (e) {
            onTabShown(e.target.id.replace('rsTab-', ''));
        });
        $('.rs-goto').on('click', function (e) { e.preventDefault(); showTab($(this).data('tab')); });

        $('#rsBtnPress').on('click', function () {
            $.ajax({ url: API + '/press', method: 'POST', timeout: 10000 }).done(function () {
                $.jGrowl('Test press sent (not recorded in Activity)', { themeState: 'success' });
                setTimeout(refreshStatus, 1500);
            }).fail(function (xhr) {
                var msg = (xhr.responseJSON && xhr.responseJSON.message) || xhr.statusText;
                $.jGrowl('Test press failed: ' + msg, { themeState: 'danger' });
            });
        });
        $('#rsBtnShowOn').on('click', function () {
            runCommand('Remote Speaker - On Until Show Ends', [], 'Speaker on until the show ends');
        });
        $('#rsBtnTest').on('click', function () { runCommand('Remote Speaker - Test On', ['30'], 'Speaker on for 30 seconds'); });
        $('#rsBtnOff').on('click', function () { runCommand('Remote Speaker - Off', [], 'Speaker turned off'); });

        var $list = $('#rsWindows');
        function idxOf(el) { return $(el).closest('.rs-window').data('idx'); }
        $list.on('change input', '.rs-w-start, .rs-w-end', function () {
            editWindows[idxOf(this)][$(this).hasClass('rs-w-start') ? 'start' : 'end'] = $(this).val();
            validateSchedule();
        });
        $list.on('input change', '.rs-w-vol', function () {
            var w = editWindows[idxOf(this)];
            w.volume = parseInt($(this).val(), 10) || 0;
            $(this).closest('.rs-window').find('.rs-w-vlabel').text(volumeLabel(w.volume));
            validateSchedule();
        });
        $list.on('click', '.rs-w-del', function () {
            editWindows.splice(idxOf(this), 1);
            renderScheduleEditor();
        });
        $list.on('click', '.rs-w-up, .rs-w-down', function () {
            var i = idxOf(this), j = i + ($(this).hasClass('rs-w-up') ? -1 : 1);
            var t = editWindows[i];
            editWindows[i] = editWindows[j];
            editWindows[j] = t;
            renderScheduleEditor();
        });
        $('#rsAddWindow').on('click', function () {
            var last = editWindows[editWindows.length - 1];
            var m = last ? toMinutes(last.end) : null;
            editWindows.push(m === null
                ? { start: '17:00', end: '22:00', volume: 80 }
                : { start: last.end, end: fromMinutes(m + 60), volume: last.volume });
            renderScheduleEditor();
        });
        $('#rsRevertSchedule').on('click', function () {
            editWindows = JSON.parse(JSON.stringify(savedWindows));
            renderScheduleEditor();
        });
        $('#rsSaveSchedule').on('click', saveSchedule);
        $(window).on('beforeunload', function () {
            if (scheduleDirty()) { return 'The schedule has unsaved changes.'; }
        });

        $('#rsRefreshHistory').on('click', loadHistory);
        $('#rsClearHistory').on('click', clearHistory);

        $(document).on('input change', '#RSTuneFreq, #RSFreqUnits', updateTunePreview);
        updateTunePreview();

        loadSchedule();
        refreshStatus();
        setInterval(function () { if (!document.hidden) { refreshStatus(); } }, 2000);
        onTabShown($app.data('tab'));
    });
})(jQuery);
