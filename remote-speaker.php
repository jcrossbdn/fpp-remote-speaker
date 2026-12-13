<?php
// Remote Speaker plugin page. Runs inside FPP's plugin.php wrapper, so
// $settings, $pluginSettings and the PrintSetting* helpers are available.
// Behaviour lives in js/remote-speaker.js and css/remote-speaker.css, which
// plugin.php loads automatically.
$rsTabs = array('status' => 'Status', 'schedule' => 'Schedule', 'settings' => 'Settings', 'activity' => 'Activity', 'setup' => 'Setup');
$rsTab = (isset($_GET['tab']) && isset($rsTabs[$_GET['tab']])) ? $_GET['tab'] : 'status';
$rsIcons = array('status' => 'fa-gauge-high', 'schedule' => 'fa-clock', 'settings' => 'fa-sliders', 'activity' => 'fa-chart-column', 'setup' => 'fa-screwdriver-wrench');
?>
<div id="rsApp" class="rs-app" data-tab="<?php echo $rsTab; ?>">
    <h1 class="title">Remote Speaker</h1>
    <div class="pageContent">

        <div id="rsHelperAlert" class="alert alert-danger d-none" role="alert">
            <i class="fas fa-triangle-exclamation"></i>
            <strong>The Remote Speaker helper is not running.</strong>
            Button presses will be recorded but the speaker cannot turn on. It starts with fppd;
            try <em>Restart FPPD</em>, then check <code>plugin-fpp-remote-speaker.log</code> under
            Content Setup &rarr; File Manager &rarr; Logs.
        </div>

        <ul class="nav nav-tabs rs-tabs" role="tablist">
            <?php foreach ($rsTabs as $id => $label): ?>
                <li class="nav-item" role="presentation">
                    <button class="nav-link<?php echo $id == $rsTab ? ' active' : ''; ?>" id="rsTab-<?php echo $id; ?>"
                        data-bs-toggle="tab" data-bs-target="#rsPane-<?php echo $id; ?>" type="button" role="tab"
                        aria-controls="rsPane-<?php echo $id; ?>" aria-selected="<?php echo $id == $rsTab ? 'true' : 'false'; ?>">
                        <i class="fas <?php echo $rsIcons[$id]; ?>"></i>
                        <span class="rs-tab-label"><?php echo $label; ?></span>
                    </button>
                </li>
            <?php endforeach; ?>
        </ul>

        <div class="tab-content border border-top-0 rounded-bottom p-2 p-md-3 mb-3">

            <!-- ============================== STATUS ============================== -->
            <div class="tab-pane fade<?php echo $rsTab == 'status' ? ' show active' : ''; ?>" id="rsPane-status" role="tabpanel" aria-labelledby="rsTab-status">
                <div class="row g-3">
                    <div class="col-12 col-lg-6 col-xxl-3">
                        <div class="card h-100 rs-speaker-card" id="rsSpeakerCard">
                            <div class="card-body">
                                <div class="d-flex align-items-center gap-3">
                                    <div class="rs-big-icon" id="rsSpeakerIcon"><i class="fas fa-volume-xmark"></i></div>
                                    <div class="flex-grow-1">
                                        <div class="text-body-secondary small text-uppercase">Speaker</div>
                                        <div class="fs-3 fw-semibold" id="rsSpeakerState">&hellip;</div>
                                        <div class="small" id="rsSpeakerDetail"></div>
                                    </div>
                                </div>
                                <div class="d-flex flex-wrap gap-2 mt-3">
                                    <button type="button" class="btn btn-primary" id="rsBtnPress" title="Same rules as the real button, but not recorded in the Activity history or totals">
                                        <i class="fas fa-hand-pointer"></i> Press Button
                                    </button>
                                    <button type="button" class="btn btn-outline-success" id="rsBtnShowOn" title="Stay on until the show stops, ignoring the song/time limit and the allowed times">
                                        <i class="fas fa-infinity"></i> On Until Show Ends
                                    </button>
                                    <button type="button" class="btn btn-outline-secondary" id="rsBtnTest" title="Turn the speaker on for 30 seconds, ignoring the show and the schedule">
                                        <i class="fas fa-volume-high"></i> Test 30s
                                    </button>
                                    <button type="button" class="btn btn-outline-danger" id="rsBtnOff">
                                        <i class="fas fa-power-off"></i> Off
                                    </button>
                                </div>
                            </div>
                        </div>
                    </div>
                    <div class="col-12 col-md-6 col-lg-6 col-xxl-3">
                        <div class="card h-100">
                            <div class="card-body">
                                <div class="text-body-secondary small text-uppercase">Show</div>
                                <div class="fs-5 fw-semibold" id="rsShowState">&hellip;</div>
                                <div class="small text-break" id="rsShowSong"></div>
                                <div class="progress mt-2 d-none" id="rsShowProgressWrap" role="progressbar" aria-label="Song progress">
                                    <div class="progress-bar" id="rsShowProgress" style="width: 0%"></div>
                                </div>
                                <div class="small text-body-secondary mt-1" id="rsShowTimes"></div>
                                <div class="small mt-1" id="rsShowSource"></div>
                            </div>
                        </div>
                    </div>
                    <div class="col-12 col-md-6 col-lg-6 col-xxl-3">
                        <div class="card h-100">
                            <div class="card-body">
                                <div class="text-body-secondary small text-uppercase">Allowed Times</div>
                                <div class="fs-5 fw-semibold" id="rsWindowState">&hellip;</div>
                                <div class="small" id="rsWindowDetail"></div>
                                <div class="small mt-1" id="rsFppClock"></div>
                                <div class="rs-timeline rs-timeline-sm mt-2" id="rsStatusTimeline" aria-hidden="true"></div>
                            </div>
                        </div>
                    </div>
                    <div class="col-12 col-md-6 col-lg-6 col-xxl-3">
                        <div class="card h-100">
                            <div class="card-body">
                                <div class="text-body-secondary small text-uppercase">FM Receiver</div>
                                <div class="fs-5 fw-semibold" id="rsRxState">&hellip;</div>
                                <div class="small text-break" id="rsRxDetail"></div>
                                <div class="rs-level mt-2" id="rsRxLevel" aria-hidden="true"></div>
                            </div>
                        </div>
                    </div>
                </div>

                <div class="row g-3 mt-0">
                    <div class="col-12 col-md-6">
                        <div class="card h-100">
                            <div class="card-body small">
                                <div class="text-body-secondary text-uppercase mb-1">Last Press</div>
                                <div id="rsLastPress" class="fs-6">None yet</div>
                            </div>
                        </div>
                    </div>
                    <div class="col-12 col-md-6">
                        <div class="card h-100">
                            <div class="card-body small">
                                <div class="text-body-secondary text-uppercase mb-1">Button Light</div>
                                <div id="rsEffectState" class="fs-6">&hellip;</div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>

            <!-- ============================== SCHEDULE ============================== -->
            <div class="tab-pane fade<?php echo $rsTab == 'schedule' ? ' show active' : ''; ?>" id="rsPane-schedule" role="tabpanel" aria-labelledby="rsTab-schedule">
                <p class="mb-2">
                    The button only works inside these time windows, and the speaker plays at the window's volume.
                    A window that ends before it starts runs past midnight (22:00&ndash;02:00); one that starts and
                    ends at the same time covers the whole day. When windows overlap, the first one in the list wins.
                </p>
                <div class="rs-timeline mb-1" id="rsScheduleTimeline" aria-hidden="true"></div>
                <div class="d-flex justify-content-between small text-body-secondary mb-3 rs-timeline-scale" aria-hidden="true">
                    <span>00</span><span>06</span><span>12</span><span>18</span><span>24</span>
                </div>

                <div id="rsWindows" class="vstack gap-2"></div>

                <div id="rsScheduleWarnings" class="mt-2"></div>

                <div class="d-flex flex-wrap gap-2 mt-3">
                    <button type="button" class="btn btn-outline-primary" id="rsAddWindow"><i class="fas fa-plus"></i> Add Window</button>
                    <div class="ms-auto d-flex gap-2">
                        <button type="button" class="btn btn-outline-secondary" id="rsRevertSchedule" disabled>Revert</button>
                        <button type="button" class="btn btn-success" id="rsSaveSchedule" disabled><i class="fas fa-floppy-disk"></i> Save Schedule</button>
                    </div>
                </div>
                <p class="small text-body-secondary mt-3 mb-0">
                    The receiver has 16 volume steps (0&ndash;15), so the percentage is rounded to the nearest step.
                    The same percentage is written to this FPP's volume when <em>Mirror State to FPP Volume</em> is on.
                </p>
            </div>

            <!-- ============================== SETTINGS ============================== -->
            <div class="tab-pane fade<?php echo $rsTab == 'settings' ? ' show active' : ''; ?>" id="rsPane-settings" role="tabpanel" aria-labelledby="rsTab-settings">
                <p class="small text-body-secondary">Changes save as you make them and take effect within a second.</p>
                <?php
                PrintSettingGroup('rsGeneral', '', '', 1, 'fpp-remote-speaker');
                PrintSettingGroup('rsShow', '', '', 1, 'fpp-remote-speaker');
                PrintSettingGroup('rsReceiver', '', '', 1, 'fpp-remote-speaker');
                PrintSettingGroup('rsEffects', '', '', 1, 'fpp-remote-speaker');
                PrintSettingGroup('rsHistory', '', '', 1, 'fpp-remote-speaker');
                ?>
            </div>

            <!-- ============================== ACTIVITY ============================== -->
            <div class="tab-pane fade<?php echo $rsTab == 'activity' ? ' show active' : ''; ?>" id="rsPane-activity" role="tabpanel" aria-labelledby="rsTab-activity">
                <div class="row g-3 mb-3" id="rsStats">
                    <div class="col-6 col-lg-3"><div class="card h-100"><div class="card-body">
                        <div class="text-body-secondary small text-uppercase">Today</div>
                        <div class="fs-3 fw-semibold" id="rsStatToday">0</div>
                        <div class="small text-body-secondary" id="rsStatTodaySub">presses</div>
                    </div></div></div>
                    <div class="col-6 col-lg-3"><div class="card h-100"><div class="card-body">
                        <div class="text-body-secondary small text-uppercase">Last 7 Days</div>
                        <div class="fs-3 fw-semibold" id="rsStatWeek">0</div>
                        <div class="small text-body-secondary" id="rsStatWeekSub">presses</div>
                    </div></div></div>
                    <div class="col-6 col-lg-3"><div class="card h-100"><div class="card-body">
                        <div class="text-body-secondary small text-uppercase">Busiest Day</div>
                        <div class="fs-3 fw-semibold" id="rsStatBest">&ndash;</div>
                        <div class="small text-body-secondary" id="rsStatBestSub"></div>
                    </div></div></div>
                    <div class="col-6 col-lg-3"><div class="card h-100"><div class="card-body">
                        <div class="text-body-secondary small text-uppercase">Past Year</div>
                        <div class="fs-3 fw-semibold" id="rsStatYear">0</div>
                        <div class="small text-body-secondary" id="rsStatYearSub">presses</div>
                    </div></div></div>
                </div>

                <div class="card mb-3">
                    <div class="card-body">
                        <div class="d-flex flex-wrap align-items-center gap-2 mb-2">
                            <h5 class="mb-0 me-auto">Presses per Day <span class="small text-body-secondary">(last 30 days)</span></h5>
                            <span class="small"><span class="rs-key bg-success"></span> turned the speaker on</span>
                            <span class="small"><span class="rs-key bg-secondary"></span> ignored</span>
                        </div>
                        <div class="rs-chart" id="rsChart"></div>
                        <div class="d-flex justify-content-between small text-body-secondary mt-1" id="rsChartScale"></div>
                    </div>
                </div>

                <div class="card">
                    <div class="card-body">
                        <div class="d-flex flex-wrap align-items-center gap-2 mb-2">
                            <h5 class="mb-0 me-auto">Recent Presses</h5>
                            <button type="button" class="btn btn-sm btn-outline-secondary" id="rsRefreshHistory"><i class="fas fa-rotate"></i> Refresh</button>
                            <button type="button" class="btn btn-sm btn-outline-danger" id="rsClearHistory"><i class="fas fa-trash"></i> Delete History</button>
                        </div>
                        <p class="small text-body-secondary mb-2" id="rsRetention"></p>
                        <div class="table-responsive">
                            <table class="table table-sm table-hover align-middle mb-0">
                                <thead>
                                    <tr><th>When</th><th>Result</th><th class="d-none d-md-table-cell">Song</th></tr>
                                </thead>
                                <tbody id="rsHistoryBody">
                                    <tr><td colspan="3" class="text-body-secondary">Loading&hellip;</td></tr>
                                </tbody>
                            </table>
                        </div>
                    </div>
                </div>
            </div>

            <!-- ============================== SETUP ============================== -->
            <div class="tab-pane fade<?php echo $rsTab == 'setup' ? ' show active' : ''; ?>" id="rsPane-setup" role="tabpanel" aria-labelledby="rsTab-setup">
                <ol class="rs-steps">
                    <li>
                        <h5>Wire the button</h5>
                        <p>Connect a normally-open push button between a GPIO pin and ground. The original build used
                            header pin 37 (<strong>P1-37</strong>, GPIO26) for the music button and pin 35
                            (<strong>P1-35</strong>, GPIO19) for the donation box sensor. Pin 35 is also an audio (I2S) pin,
                            so pick another one if you add an I2S sound card.</p>
                    </li>
                    <li>
                        <h5>Map it to the plugin's command</h5>
                        <p>Open <a href="gpio.php" target="_blank">Input/Output Setup &rarr; GPIO Inputs</a> and add a
                            trigger for the pin:</p>
                        <ul>
                            <li>Pull: <strong>Pull Up</strong> (the button pulls the pin to ground)</li>
                            <li>Debounce: <strong>100&nbsp;ms</strong> or more, edge <strong>Falling</strong></li>
                            <li>Falling: command <strong>Remote Speaker - Button Press</strong></li>
                        </ul>
                        <p>For the donation box, add a second trigger that runs <strong>Remote Speaker - Donation</strong>.
                            Use <em>Press Button</em> on the Status tab to test without touching the hardware.</p>
                    </li>
                    <li>
                        <h5>Connect the FM receiver</h5>
                        <p>Flash <code>arduino/si4703_serial_radio/si4703_serial_radio.ino</code> (in this plugin's folder) to the
                            Arduino driving the Si4703, plug it into a USB port, and choose it under
                            <a href="#" class="rs-goto" data-tab="settings">Settings &rarr; FM Receiver</a>. The plugin sends
                            <code>v0</code>&ndash;<code>v15</code> to set the volume and turns it to <code>v0</code> when the
                            speaker is off. If the Arduino restarts, the plugin sets the volume again.</p>
                    </li>
                    <li>
                        <h5>Run this FPP as a remote</h5>
                        <p>Put this FPP in <strong>Remote</strong> mode with MultiSync on, like your other remotes. The plugin
                            finds the master from the sync packets it sends and asks it directly whether the show is
                            playing and which song is on, so this remote doesn't need the show's sequence or audio files.
                            The master is found the first time it plays after this FPP starts; the Status tab shows which
                            one is in use. If the master stops answering, the plugin uses this FPP's own status until it's back.</p>
                    </li>
                    <li>
                        <h5>Set the allowed times</h5>
                        <p>On the <a href="#" class="rs-goto" data-tab="schedule">Schedule</a> tab, add the windows when visitors
                            may turn the speaker on, and the volume for each.</p>
                    </li>
                    <li>
                        <h5>Optional: light the button</h5>
                        <p>Choose a <em>Button-Ready Effect</em> under Settings &rarr; Lights. It loops while the speaker can be
                            turned on and stops while it is playing.</p>
                    </li>
                </ol>
                <div class="alert alert-info mb-0">
                    <i class="fas fa-circle-info"></i>
                    If this FPP is the player itself (not a remote), the plugin simply uses its own status. To follow a
                    different FPP than the one MultiSync reports, enter its address under Settings &rarr; Show Detection
                    &rarr; Master Address Override.
                    The plugin's commands can also be run from playlists, schedules or MQTT like any other FPP command.
                </div>
            </div>
        </div>
    </div>
</div>
