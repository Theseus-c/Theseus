<?php
if ($argc < 4) {
    die("Usage: php merge_coverage.php <coverage_dir> <start_date> <end_date>\n");
}

$coverageDir = $argv[1];
$startDate = DateTime::createFromFormat('Y-m-d-H-i-s', $argv[2]);
$endDate = DateTime::createFromFormat('Y-m-d-H-i-s', $argv[3]);

if (!$startDate || !$endDate) {
    die("Invalid date format. Use Y-m-d-H-i-s\n");
}

$coverageData = [];
$files = glob("$coverageDir/merge-coverage-*");

foreach ($files as $file) {
    if (preg_match('/merge-coverage-(\d{4}-\d{2}-\d{2}-\d{2}-\d{2}-\d{2})/', $file, $matches)) {
	if (empty($matches)) {
            continue;
        }
        $fileDate = DateTime::createFromFormat('Y-m-d-H-i-s', $matches[1]);
        if ($fileDate && $fileDate >= $startDate && $fileDate <= $endDate) {
            $data = json_decode(file_get_contents($file), true);
            if (is_array($data)) {
                foreach ($data as $filePath => $lines) {
                    if (!isset($coverageData[$filePath])) {
                        $coverageData[$filePath] = [];
                    }
                    foreach ($lines as $line => $count) {
                        if (isset($coverageData[$filePath][$line])) {
                            $coverageData[$filePath][$line] += $count;
                        } else {
                            $coverageData[$filePath][$line] = $count;
                        }
                    }
                }
            }
        }
    }
}

$outputFile = "$coverageDir/merged-coverage-".date('d-H-i').".json";
file_put_contents($outputFile, json_encode($coverageData));

echo "Merged coverage data written to $outputFile\n";

