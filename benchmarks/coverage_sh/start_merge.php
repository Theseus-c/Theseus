<?php
$coverageDir = '/var/www/html/coverage';

$flagFile = '/var/www/html/coverage/merge_running.flag';
file_put_contents($flagFile, '1'); 

$pid = pcntl_fork();

if ($pid == -1) {
    die("create error\n");
} elseif ($pid) {
    echo "start subprocess ID: $pid\n";
    exit; 
} else {
    set_time_limit(0);

    while (file_exists($flagFile)) {
        $currentTime = time();

        $oneMinuteAgo = $currentTime - 60;

        $mergedCoverage = [];

        foreach (glob("$coverageDir/coverage-*.json") as $file) {
            preg_match('/coverage-(\d{4}-\d{2}-\d{2}-\d{2}-\d{2}-\d{2})-(\d{8})\.json/', basename($file), $matches);
            if (empty($matches)) {
                continue;
            }

            $fileTime = strtotime(str_replace('-', ' ', $matches[1]));

            if ($fileTime <= $oneMinuteAgo) {
                $data = json_decode(file_get_contents($file), true);
                if (is_array($data)) {
                    foreach ($data as $filePath => $lines) {
                        //if (strpos($filePath, '/vendor/') !== false) {
                        //    continue;
                        //}

                        if (!isset($mergedCoverage[$filePath])) {
                            $mergedCoverage[$filePath] = [];
                        }
                        foreach ($lines as $line => $hit) {
                            if (!isset($mergedCoverage[$filePath][$line])) {
                                $mergedCoverage[$filePath][$line] = 0;
                            }
                            $mergedCoverage[$filePath][$line] += $hit;
                        }
                    }
                }
                unlink($file);
            }
        }

        if (!empty($mergedCoverage)) {
            $mergedFileName = "$coverageDir/merge-coverage-" . date('Y-m-d-H-i-s', $oneMinuteAgo) . '.json';
            file_put_contents($mergedFileName, json_encode($mergedCoverage));
        }

        sleep(180);
    }

    echo "Done\n";
    exit; 
}
?>
