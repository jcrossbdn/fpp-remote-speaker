<?php
// Remote Speaker help: renders the plugin's README.md with Parsedown.
//
// Shown two ways, from the same file:
//  - the Help menu entry (menu.inc), inside FPP's normal page wrapper;
//  - FPP's help window (F1 / the help button) on the plugin page. FPP loads
//    help/<plugin page file name> from the plugin folder for that, i.e.
//    plugin.php?plugin=fpp-remote-speaker&nopage=1&page=help/remote-speaker.php
//
// IDs are prefixed so they can't clash with the plugin page underneath the
// help window.

require_once __DIR__ . '/Parsedown.php';

$rsHelpRepo = 'fpp-remote-speaker';
$rsHelpReadme = dirname(__DIR__) . '/README.md';
$rsHelpMarkdown = is_readable($rsHelpReadme) ? file_get_contents($rsHelpReadme) : "README.md is missing from the plugin folder.";

$rsHelpParser = new Parsedown();
$rsHelpParser->setSafeMode(true);   // the README is ours, but never pass raw HTML through
$rsHelpHtml = $rsHelpParser->text($rsHelpMarkdown);

// Relative image and link targets point at files in the plugin folder: serve
// them through FPP's plugin file handler. Absolute URLs and #anchors are left alone.
$rsHelpHtml = preg_replace_callback(
    '/\b(src|href)="([^"]+)"/i',
    function ($m) use ($rsHelpRepo) {
        $url = html_entity_decode($m[2], ENT_QUOTES);
        if (preg_match('#^([a-z][a-z0-9+.-]*:|/|\#)#i', $url)) {
            return $m[0];
        }
        $target = 'plugin.php?plugin=' . $rsHelpRepo . '&file=' . rawurlencode($url) . '&nopage=1';
        return $m[1] . '="' . htmlspecialchars($target, ENT_QUOTES) . '"' .
            (strtolower($m[1]) === 'href' ? ' target="_blank"' : '');
    },
    $rsHelpHtml
);

// Links out of the help open in a new tab, so the help window stays put.
$rsHelpHtml = preg_replace('#<a href="(https?://[^"]+)"#i', '<a href="$1" target="_blank" rel="noopener"', $rsHelpHtml);

// Bootstrap styling for what Parsedown produces.
$rsHelpHtml = str_replace('<table>', '<div class="table-responsive"><table class="table table-sm table-striped align-middle">', $rsHelpHtml);
$rsHelpHtml = str_replace('</table>', '</table></div>', $rsHelpHtml);

// The README's own title is replaced by the heading below.
$rsHelpHtml = preg_replace('#^\s*<h1>.*?</h1>#s', '', $rsHelpHtml, 1);

// Anchors on every h2/h3; the contents list shows the h2 sections.
$rsHelpToc = array();
$rsHelpUsed = array();
$rsHelpHtml = preg_replace_callback(
    '#<h([23])>(.*?)</h\1>#s',
    function ($m) use (&$rsHelpToc, &$rsHelpUsed) {
        $text = trim(html_entity_decode(strip_tags($m[2]), ENT_QUOTES));
        $id = 'rsHelp-' . trim(preg_replace('/[^a-z0-9]+/', '-', strtolower($text)), '-');
        $base = $id;
        for ($i = 2; isset($rsHelpUsed[$id]); $i++) {
            $id = $base . '-' . $i;
        }
        $rsHelpUsed[$id] = true;
        $rsHelpToc[] = array('level' => intval($m[1]), 'id' => $id, 'text' => $text);
        $top = $m[1] == '2' ? ' <a href="#rsHelpTop" class="rs-help-top small fw-normal" title="Back to the top">&uarr; top</a>' : '';
        return '<h' . $m[1] . ' id="' . $id . '">' . $m[2] . $top . '</h' . $m[1] . '>';
    },
    $rsHelpHtml
);
?>
<div class="rs-help" id="rsHelpTop">
    <style>
        .rs-help h2 { margin-top: 1.75rem; padding-bottom: .25rem; border-bottom: 1px solid var(--bs-border-color); }
        .rs-help h3 { margin-top: 1.25rem; font-size: 1.15rem; }
        .rs-help .rs-help-top { margin-left: .5rem; text-decoration: none; }
        .rs-help .rs-help-toc ul { margin-bottom: 0; }
        .rs-help .rs-help-toc ul { columns: 2 14rem; }
        .rs-help code { word-break: break-word; }
        .rs-help pre code { word-break: normal; }
    </style>
    <div class="d-flex flex-wrap align-items-center gap-2 mb-2">
        <h2 class="mb-0 me-auto border-0">Remote Speaker Help</h2>
        <a class="btn btn-sm btn-outline-secondary" href="https://github.com/jcrossbdn/fpp-remote-speaker#readme" target="_blank" rel="noopener">
            <i class="fab fa-github"></i> View on GitHub
        </a>
    </div>

    <?php if (count($rsHelpToc)): ?>
        <nav class="rs-help-toc card card-body py-2 mb-3" aria-label="Help contents">
            <div class="fw-semibold mb-1">Contents</div>
            <ul class="list-unstyled mb-0 small">
                <?php foreach ($rsHelpToc as $t): if ($t['level'] != 2) continue; ?>
                    <li class="rs-l<?php echo $t['level']; ?>">
                        <a href="#<?php echo $t['id']; ?>"><?php echo htmlspecialchars($t['text']); ?></a>
                    </li>
                <?php endforeach; ?>
            </ul>
        </nav>
    <?php endif; ?>

    <?php echo $rsHelpHtml; ?>
</div>
