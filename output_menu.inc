<?php

$pages = Array(
	'name' => "Remote Speaker Plugin",
	'type' => "content",
	'page' => "fpp-remote-speaker.php");

?>

<li><a href="<?php echo preg_replace('/.*\/plugins\/(.*)/', 'plugin.php?plugin=$1&page=fpp-remote-speaker.php', dirname(__FILE__)); ?>">Remote Speaker Plugin</a></li>