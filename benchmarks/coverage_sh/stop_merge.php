<?php
$flagFile = '/var/www/html/coverage/merge_running.flag';

if (file_exists($flagFile)) {
    unlink($flagFile);
    echo "done\n";
} else {
    echo "unstart\n";
}
?>
