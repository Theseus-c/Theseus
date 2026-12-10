<?php

if ($argc < 6) {
    die("Usage: php compare_coverage.php <app_name> <tool1> <tool2> <json1> <json2>\n");
}

$app_name = $argv[1];
$tool1 = $argv[2];
$tool2 = $argv[3];
$json1 = json_decode(file_get_contents($argv[4]), true);
$json2 = json_decode(file_get_contents($argv[5]), true);


if (!is_array($json1) || !is_array($json2)) {
    die("Invalid JSON format in one of the files.\n");
}

$timestamp = date("d-H-i");
$filename = "{$app_name}_coverage_comparison_{$tool1}_{$tool2}_{$timestamp}.json";

$result = [
    "only_in_json1" => ["files" => [], "lines" => [], "count" => 0],
    "only_in_json2" => ["files" => [], "lines" => [], "count" => 0],
    "in_both" => ["files" => [], "lines" => [], "count" => 0],
];

$allFiles = array_unique(array_merge(array_keys($json1), array_keys($json2)));

foreach ($allFiles as $file) {
    $inJson1 = isset($json1[$file]);
    $inJson2 = isset($json2[$file]);

    if ($inJson1 && !$inJson2) {
        $result["only_in_json1"]["files"][] = $file;
    } elseif (!$inJson1 && $inJson2) {
        $result["only_in_json2"]["files"][] = $file;
    } else {
        $result["in_both"]["files"][] = $file;
    }

    $lines1 = $inJson1 ? $json1[$file] : array();
    $lines2 = $inJson2 ? $json2[$file] : array();
    $allLines = array_unique(array_merge(array_keys($lines1), array_keys($lines2)));

    foreach ($allLines as $line) {
        $inJson1 = isset($lines1[$line]);
        $inJson2 = isset($lines2[$line]);

        if ($inJson1 && !$inJson2) {
            $result["only_in_json1"]["lines"][$file][$line] = $lines1[$line];
            $result["only_in_json1"]["count"]++;
        } elseif (!$inJson1 && $inJson2) {
            $result["only_in_json2"]["lines"][$file][$line] = $lines2[$line];
            $result["only_in_json2"]["count"]++;
        } elseif ($inJson1 && $inJson2) {
            $result["in_both"]["lines"][$file][$line] = [$lines1[$line], $lines2[$line]];
            $result["in_both"]["count"]++;
        }
    }
}

file_put_contents($filename, json_encode($result, JSON_PRETTY_PRINT));

echo "Comparison completed. Results saved in {$filename}\n";