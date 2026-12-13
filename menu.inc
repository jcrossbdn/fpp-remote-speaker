<?php
// One entry per menu area (PLUGIN_GUIDELINES.md 9.1). The status and content
// entries open the plugin page on its Status tab; the help entry shows
// README.md (help/remote-speaker.php, which is also what FPP's F1 help window
// loads on the plugin page).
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
    array(
        'text' => 'Remote Speaker',
        'type' => 'help',
        'page' => 'help/remote-speaker.php',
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
