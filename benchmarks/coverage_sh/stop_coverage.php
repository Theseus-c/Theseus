<?php
$coverage = xdebug_get_code_coverage();
$timestamp = microtime(true);
$microseconds = sprintf("%08d", ($timestamp - floor($timestamp)) * 100000000);
file_put_contents('/var/www/html/coverage/coverage-'.date('Y-m-d-H-i-s').'-'.$microseconds.'.json', json_encode($coverage));
xdebug_stop_code_coverage();
?>
