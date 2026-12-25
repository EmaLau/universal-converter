<?php
declare(strict_types=1);

namespace OCA\UniversalConverter\Service;

use OCA\UniversalConverter\BackgroundJob\FinalizeJob;
use OCP\BackgroundJob\IJobList;
use OCP\Files\File;
use OCP\Files\Folder;
use OCP\Files\IRootFolder;
use OCP\ICache;
use OCP\ICacheFactory;
use OCP\IL10N;
use Psr\Log\LoggerInterface;

/**
 * Avvia le conversioni e gli strumenti PDF e salva il risultato accanto all'originale.
 * Il salvataggio lo fa chi arriva prima: il browser che interroga lo stato oppure FinalizeJob (cron),
 * cosi' il file arriva anche se l'utente chiude la pagina.
 */
class Jobs {
	private const TTL = 172800;
	/** voce del menu "Strumenti PDF" -> [strumento del server, opzioni fisse] */
	private const TOOLS = [
		'merge' => ['merge', []],
		'compress' => ['compress', ['level' => 'medium']],
		'compress-high' => ['compress', ['level' => 'high']],
		'ocr' => ['ocr', []],
		'numbers' => ['stamp', ['numbers' => 'true', 'num_format' => '{n} / {tot}']],
		'rotate' => ['rotate', ['angle' => '90']],
		'protect' => ['protect', []],
		'unlock' => ['unlock', []],
		'clean' => ['metadata', ['clean' => 'true']],
		'pdfa' => ['pdfa', []],
		'repair' => ['repair', []],
		'chain' => ['chain', []],
	];
	private ICache $cache;

	public function __construct(
		private ConverterClient $client,
		private IRootFolder $rootFolder,
		private IJobList $jobList,
		ICacheFactory $cacheFactory,
		private LoggerInterface $logger,
		private IL10N $l,
	) {
		$this->cache = $cacheFactory->createDistributed('universal_converter-jobs');
	}

	private function file(string $uid, int $fileId): File {
		$node = $this->rootFolder->getUserFolder($uid)->getFirstNodeById($fileId);
		if (!$node instanceof File || !$node->isReadable()) {
			throw new ConvertException($this->l->t('File not found'));
		}
		return $node;
	}

	public function start(string $uid, int $fileId, string $target): string {
		return $this->follow($this->client->submit($this->file($uid, $fileId), $target), $uid, $fileId);
	}

	/**
	 * Strumento PDF su un file (o su piu' file, per unirli); il risultato va accanto al primo.
	 * @param list<int> $fileIds
	 */
	public function startTool(string $uid, array $fileIds, string $tool, #[\SensitiveParameter] string $password, string $chain): string {
		if (!isset(self::TOOLS[$tool]) || !$fileIds) {
			throw new ConvertException($this->l->t('Unknown tool'));
		}
		[$name, $options] = self::TOOLS[$tool];
		if ($tool === 'protect' || $tool === 'unlock') {
			$options['password'] = $password;
		} elseif ($tool === 'chain') {
			$options['chain'] = $chain;
		}
		$files = array_map(fn ($id) => $this->file($uid, (int)$id), array_values(array_slice($fileIds, 0, 100)));
		return $this->follow($this->client->submitTool($files, $name, $options), $uid, (int)$fileIds[0]);
	}

	private function follow(string $job, string $uid, int $fileId): string {
		$this->cache->set("job:$job", ['uid' => $uid, 'fileId' => $fileId, 'state' => 'pending'], self::TTL);
		$this->jobList->add(FinalizeJob::class, ['job' => $job, 'uid' => $uid, 'ts' => time()]);
		return $job;
	}

	/** Stato per il browser; se il convertitore ha finito, salva il file. */
	public function poll(string $uid, string $job): array {
		$info = $this->cache->get("job:$job");
		if (!is_array($info) || $info['uid'] !== $uid) {
			throw new ConvertException($this->l->t('Unknown or expired conversion'));
		}
		if (isset($info['result'])) {
			return $info['result'];
		}
		$st = $this->client->status($job);
		if ($st === null) {
			// i risultati con una password si scaricano una volta sola: il server li ha gia' tolti, ma qualcuno li sta salvando
			if ($this->cache->hasKey("lock:$job")) {
				return ['state' => 'running', 'step' => $this->l->t('Saving…'), 'progress' => 1];
			}
			$info = $this->cache->get("job:$job");  // forse l'ha appena salvata qualcun altro
			if (is_array($info) && isset($info['result'])) {
				return $info['result'];
			}
			return $this->finish($job, $info ?: [], ['state' => 'error', 'error' => $this->l->t('The converter lost the job (restarted?)')]);
		}
		if ($st['state'] === 'error') {
			$this->client->delete($job);
			return $this->finish($job, $info, ['state' => 'error', 'error' => (string)($st['error'] ?? 'errore')]);
		}
		if ($st['state'] !== 'done') {
			return ['state' => $st['state'], 'progress' => $st['progress'] ?? null, 'step' => $st['step'] ?? '', 'position' => $st['position'] ?? null];
		}
		return $this->save($job, $st);
	}

	private function finish(string $job, array $info, array $result): array {
		$this->cache->set("job:$job", $info + ['result' => $result], 86400);
		return $result;
	}

	private function save(string $job, array $st): array {
		if (!$this->cache->add("lock:$job", 1, 900)) {
			return ['state' => 'running', 'step' => $this->l->t('Saving…'), 'progress' => 1];
		}
		try {
			$info = $this->cache->get("job:$job");
			if (isset($info['result'])) {
				return $info['result'];
			}
			$userFolder = $this->rootFolder->getUserFolder($info['uid']);
			$src = $userFolder->getFirstNodeById((int)$info['fileId']);
			$parent = $src?->getParent();
			$notes = array_filter([(string)($st['note'] ?? '')]);
			if (!$parent instanceof Folder || !$parent->isCreatable()) {
				$parent = $userFolder;  // cartella condivisa in sola lettura: salvo nella radice
				$notes[] = $this->l->t('source folder not writable, saved in the home folder');
			}
			$name = $parent->getNonExistingName((string)$st['out_name']);
			$stream = $this->client->download($job);
			try {
				$new = $parent->newFile($name, $stream);
			} finally {
				if (is_resource($stream)) {
					fclose($stream);
				}
			}
			$this->client->delete($job);
			return $this->finish($job, $info, [
				'state' => 'done', 'fileId' => $new->getId(), 'name' => $name, 'parentId' => $parent->getId(),
				'path' => $userFolder->getRelativePath($new->getPath()), 'size' => $new->getSize(),
				'mime' => $new->getMimetype(), 'mtime' => $new->getMTime(), 'note' => implode('; ', $notes),
			]);
		} catch (\Throwable $e) {
			$this->logger->error('Convertitore: salvataggio fallito: ' . $e->getMessage(), ['app' => 'universal_converter', 'exception' => $e]);
			return $this->finish($job, $info ?? [], ['state' => 'error', 'error' => $this->l->t('Saving failed: %s', [$e->getMessage()])]);
		} finally {
			$this->cache->remove("lock:$job");
		}
	}
}
