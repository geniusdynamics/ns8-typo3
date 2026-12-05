<?php

declare(strict_types=1);

function packages(string $lock): array
{
    return array_column(
        json_decode(file_get_contents($lock), true, flags: JSON_THROW_ON_ERROR)['packages'],
        null,
        'name'
    );
}

$current = packages('composer.lock');
if ($argv[1] === '--save') {
    $manifest = is_file($argv[2]) ? file($argv[2], FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES) : [];
    $packages = array_unique([...array_map(static fn ($line) => explode(':', $line)[0], $manifest), $argv[3]]);
    $requirements = array_map(static fn ($package) => $package . ':' . $current[$package]['version'], $packages);
    file_put_contents('.extensions', implode("\n", $requirements) . "\n");
    exit;
}

foreach (packages($argv[1]) as $name => $old) {
    $new = $current[$name] ?? [];
    if (str_starts_with($name, 'typo3/cms-') && ($new['version'] ?? '') !== $old['version']) {
        fwrite(STDERR, "The requested extension would change an existing TYPO3 core package.\n");
        exit(1);
    }
}

foreach (array_slice($argv, 2) as $requirement) {
    $name = explode(':', $requirement)[0];
    if (($current[$name]['type'] ?? '') !== 'typo3-cms-extension') {
        fwrite(STDERR, "Choose a TYPO3 CMS extension from Packagist.\n");
        exit(1);
    }
}
