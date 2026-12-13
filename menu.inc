<?php
// One entry per menu area (PLUGIN_GUIDELINES.md 9.1). Both open the same
// page on its Status tab.
$menuEntries = array(
    array(
        'text' => 'Remote Speaker',
        'type' => 'status',
        'page' => 'remote-speaker.php&tab=status',
    ),
    array(
        'text' => 'Remote Speaker',
        'type' => 'content',
        'page' => 'remote-speaker.php&tab=status',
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
