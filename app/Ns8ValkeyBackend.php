<?php

declare(strict_types=1);

namespace NS8\Typo3;

use Predis\Client;
use Predis\PredisException;
use TYPO3\CMS\Core\Cache\Backend\AbstractBackend;
use TYPO3\CMS\Core\Cache\Backend\TaggableBackendInterface;
use TYPO3\CMS\Core\Cache\Exception\InvalidDataException;

/**
 * A page cache for NS8 Valkey 9+. Hash-field expiry cleans both entries and
 * tag indexes without requiring SCAN or database-wide permissions.
 */
final class Ns8ValkeyBackend extends AbstractBackend implements TaggableBackendInterface
{
    private const MAX_LIFETIME = 604800;
    private ?Client $client = null;

    private function client(): Client
    {
        if ($this->client !== null) {
            return $this->client;
        }

        $configuration = $GLOBALS['TYPO3_CONF_VARS']['EXTCONF']['ns8']['valkey'];
        $parameters = [
            'username' => $configuration['username'],
            'password' => $configuration['password'],
            'timeout' => 1.0,
            'read_write_timeout' => 1.0,
        ];
        $seeds = array_map(
            static fn (array $node): array => $parameters + ['host' => $node['host'], 'port' => $node['port']],
            $configuration['nodes']
        );
        return $this->client = $configuration['cluster']
            ? new Client($seeds, ['cluster' => 'redis', 'parameters' => $parameters])
            : new Client($seeds[0]);
    }

    private function key(string $suffix): string
    {
        $configuration = $GLOBALS['TYPO3_CONF_VARS']['EXTCONF']['ns8']['valkey'];
        $prefix = $configuration['key_prefix'] . $configuration['namespace'] . ':';
        // A cache and its tag indexes share one cluster slot.
        return $prefix . '{' . hash('sha256', $prefix . $this->cacheIdentifier) . '}:' . $suffix;
    }

    private function entry(string $identifier): ?array
    {
        $value = $this->client()->hget($this->key('entries'), $identifier);
        return $value === null ? null : json_decode($value, true, flags: JSON_THROW_ON_ERROR);
    }

    public function set($entryIdentifier, $data, array $tags = [], $lifetime = null): void
    {
        if (!is_string($data)) {
            throw new InvalidDataException('Valkey cache data must be a string.', 1788000001);
        }
        $lifetime ??= $this->defaultLifetime;
        $ttl = $lifetime > 0 ? min($lifetime, self::MAX_LIFETIME) : self::MAX_LIFETIME;
        $digests = array_values(array_unique(array_map(
            static fn (string $tag): string => hash('sha256', $tag),
            $tags
        )));
        $keys = [$this->key('entries'), ...array_map(fn (string $tag): string => $this->key('tag:' . $tag), $digests)];
        $value = json_encode(['data' => base64_encode($data), 'tags' => $digests], JSON_THROW_ON_ERROR);
        $save = <<<'LUA'
local tagCount = #KEYS
redis.call('HSET', KEYS[1], ARGV[1], ARGV[2])
redis.call('HEXPIRE', KEYS[1], ARGV[3], 'FIELDS', 1, ARGV[1])
for i = 2, tagCount do
    redis.call('HSET', KEYS[i], ARGV[1], '1')
    redis.call('HEXPIRE', KEYS[i], ARGV[3], 'FIELDS', 1, ARGV[1])
end
return 1
LUA;
        try {
            $this->client()->eval($save, count($keys), ...$keys, ...[(string) $entryIdentifier, $value, (string) $ttl]);
        } catch (PredisException) {
            // A temporary cache outage must not prevent uncached page rendering.
        }
    }

    public function get($entryIdentifier): mixed
    {
        try {
            $entry = $this->entry((string) $entryIdentifier);
            return $entry === null ? false : base64_decode($entry['data'], true);
        } catch (PredisException) {
            return false;
        }
    }

    public function has($entryIdentifier): bool
    {
        return $this->get($entryIdentifier) !== false;
    }

    public function remove($entryIdentifier): bool
    {
        return $this->client()->hdel($this->key('entries'), (string) $entryIdentifier) > 0;
    }

    public function flush(): void
    {
        $this->client()->del($this->key('entries'));
    }

    public function findIdentifiersByTag($tag): array
    {
        $digest = hash('sha256', (string) $tag);
        $identifiers = $this->client()->hkeys($this->key('tag:' . $digest));
        return array_values(array_filter($identifiers, function (string $identifier) use ($digest): bool {
            return in_array($digest, $this->entry($identifier)['tags'] ?? [], true);
        }));
    }

    public function flushByTag($tag): void
    {
        $digest = hash('sha256', (string) $tag);
        // An old index field may remain until it expires after an entry is
        // replaced. Check its current tags before deleting the current entry.
        $flush = <<<'LUA'
for _, id in ipairs(redis.call('HKEYS', KEYS[2])) do
    local entry = redis.call('HGET', KEYS[1], id)
    if entry then
        for _, tag in ipairs(cjson.decode(entry).tags) do
            if tag == ARGV[1] then
                redis.call('HDEL', KEYS[1], id)
                break
            end
        end
    end
end
return redis.call('DEL', KEYS[2])
LUA;
        $this->client()->eval($flush, 2, $this->key('entries'), $this->key('tag:' . $digest), $digest);
    }

    public function flushByTags(array $tags): void
    {
        foreach ($tags as $tag) {
            $this->flushByTag($tag);
        }
    }

    public function collectGarbage(): void
    {
        // Valkey expires fields natively.
    }
}
