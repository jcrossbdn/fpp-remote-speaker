<?php
// One entry per menu area (PLUGIN_GUIDELINES.md 9.1). Both open the same
// page; the status entry lands on the live status tab, the content entry on
// the settings tab.
$menuEntries = array(
    array(
        'text' => 'Remote Speaker',
        'type' => 'status',
        'page' => 'remote-speaker.php&tab=status',
    ),
    array(
        'text' => 'Remote Speaker',
        'type' => 'content',
        'page' => 'remote-speaker.php&tab=settings',
    ),
);

foreach ($menuEntries as $entry) {
    if ($entry['type'] != $menu) {
        continue;
    }
    printf(
        "<li><a href='plugin.php?_menu=%s&plugin=%s&page=%s'>%s</a></li>\n",
        $menu,
        $plugin,
        $entry['page'],
        $entry['text']
    );
}
