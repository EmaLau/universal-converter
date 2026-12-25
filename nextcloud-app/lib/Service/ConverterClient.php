<?php
declare(strict_types=1);

namespace OCA\UniversalConverter\Service;

use OCP\Files\File;
use OCP\Http\Client\IClientService;
use OCP\IAppConfig;
use OCP\ICache;
use OCP\ICacheFactory;
use OCP\IL10N;
use Psr\Log\LoggerInterface;

/** Parla con il server Universal Converter (API descritta in server/converter/app.py). */
class ConverterClient {
	private ICache $cache;

	public function __construct(
		private IClientService $clientService,
		private IAppConfig $appConfig,
		ICacheFactory $cacheFactory,
		private LoggerInterface $logger,
		private IL10N $l,
	) {
		$this->cache = $cacheFactory->createDistributed('universal_converter');
	}

	/** Indirizzo del server, impostato con: occ config:app:set universal_converter converter_url --value=http://... */
	public function baseUrl(): string {
		return rtrim(trim($this->appConfig->getValueString('universal_converter', 'converter_url', '')), '/');
	}

	private function url(string $path): string {
		$base = $this->baseUrl();
		if ($base === '') {
			throw new ConvertException($this->l->t('Converter address not configured (converter_url)'));
		}
		return $base . $path;
	}

	private function opts(array $extra = []): array {
		// Di solito il server sta su un indirizzo privato: il client HTTP di Nextcloud li blocca se non lo si autorizza.
		$opts = $extra + ['nextcloud' => ['allow_local_address' => true], 'timeout' => 30, 'http_errors' => false];
		$opts['headers'] = ['Accept-Language' => $this->l->getLanguageCode()] + ($opts['headers'] ?? []);  // errori e nomi nella lingua dell'utente
		// Chiave API creata nella pagina /admin del convertitore (permessi formats, convert e jobs), impostata con:
		// occ config:app:set universal_converter converter_api_key --value=uconv_...
		$key = trim($this->appConfig->getValueString('universal_converter', 'converter_api_key', ''));
		if ($key !== '') {
			$opts['headers'] = ($opts['headers'] ?? []) + ['apikey' => $key];
		}
		return $opts;
	}

	private static function detail(string $body, int $code): string {
		$d = json_decode($body, true);
		return is_array($d) && isset($d['detail']) && is_string($d['detail']) ? $d['detail'] : "HTTP $code";
	}

	/** @return array{inputs: array<string, list<string>>, categories: array<string, string>} */
	public function formats(): array {
		$cached = $this->cache->get('formats');
		if (is_array($cached)) {
			return $cached;
		}
		if ($this->baseUrl() === '') {
			return ['inputs' => [], 'categories' => []];  // non configurato: nessuna voce nel menu
		}
		try {
			$r = $this->clientService->newClient()->get($this->url('/api/formats'), $this->opts(['timeout' => 5]));
			$d = json_decode((string)$r->getBody(), true);
			if ($r->getStatusCode() === 200 && is_array($d) && isset($d['inputs'])) {
				$out = ['inputs' => $d['inputs'], 'categories' => $d['categories'] ?? []];
				$this->cache->set('formats', $out, 3600);
				return $out;
			}
		} catch (\Throwable $e) {
			$this->logger->warning('Convertitore non raggiungibile: ' . $e->getMessage(), ['app' => 'universal_converter']);
		}
		$this->cache->set('formats', ['inputs' => [], 'categories' => []], 60);
		return ['inputs' => [], 'categories' => []];
	}

	/**
	 * Strumenti PDF del server e catene salvate, per il menu "Strumenti PDF" (in cache per 5 minuti).
	 * @return array{tools: list<string>, chains: list<array{id: string, name: string}>}
	 */
	public function pdf(): array {
		$key = 'pdf-' . $this->l->getLanguageCode();  // le catene di serie hanno un nome per lingua
		$cached = $this->cache->get($key);
		if (is_array($cached)) {
			return $cached;
		}
		$out = ['tools' => [], 'chains' => []];
		if ($this->baseUrl() === '') {
			return $out;
		}
		try {
			$client = $this->clientService->newClient();
			$r = $client->get($this->url('/api/pdf'), $this->opts(['timeout' => 5]));
			$d = json_decode((string)$r->getBody(), true);
			if ($r->getStatusCode() === 200 && is_array($d)) {
				$out['tools'] = array_values(array_map(fn ($t) => (string)$t['name'], $d['tools'] ?? []));
			}
			if (in_array('chain', $out['tools'], true)) {
				$d = json_decode((string)$client->get($this->url('/api/pdf/chains'), $this->opts(['timeout' => 5]))->getBody(), true);
				$out['chains'] = array_values(array_map(fn ($c) => ['id' => (string)$c['id'], 'name' => (string)$c['name']], $d['chains'] ?? []));
			}
		} catch (\Throwable $e) {
			$this->logger->warning('Strumenti PDF del convertitore non disponibili: ' . $e->getMessage(), ['app' => 'universal_converter']);
		}
		$this->cache->set($key, $out, $out['tools'] ? 300 : 60);
		return $out;
	}

	/** Invia il file e restituisce l'id del lavoro. */
	public function submit(File $file, string $target): string {
		return $this->send('/api/jobs', 'file', [$file], ['target' => $target]);
	}

	/**
	 * Invia uno o piu' PDF a uno strumento e restituisce l'id del lavoro.
	 * @param list<File> $files
	 * @param array<string, string> $options
	 */
	public function submitTool(array $files, string $tool, #[\SensitiveParameter] array $options): string {
		return $this->send('/api/pdf/' . rawurlencode($tool), 'files', $files, $options);
	}

	/** @param list<File> $files */
	private function send(string $path, string $field, array $files, #[\SensitiveParameter] array $fields): string {
		$multipart = [];
		foreach ($fields + ['meta' => 'nextcloud'] as $name => $value) {
			$multipart[] = ['name' => $name, 'contents' => $value];
		}
		$open = [];
		try {
			foreach ($files as $file) {
				$fh = $file->fopen('r');
				if ($fh === false) {
					throw new ConvertException($this->l->t('Cannot read the file'));
				}
				$open[] = $fh;
				$multipart[] = ['name' => $field, 'contents' => $fh, 'filename' => $file->getName()];
			}
			$r = $this->clientService->newClient()->post($this->url($path), $this->opts(['timeout' => 3600, 'multipart' => $multipart]));
		} catch (ConvertException $e) {
			throw $e;
		} catch (\Throwable $e) {
			throw new ConvertException($this->l->t('Converter not reachable: %s', [$e->getMessage()]));
		} finally {
			foreach ($open as $fh) {
				if (is_resource($fh)) {
					fclose($fh);
				}
			}
		}
		$body = (string)$r->getBody();
		$d = json_decode($body, true);
		if ($r->getStatusCode() !== 201 || !is_array($d) || !isset($d['id'])) {
			throw new ConvertException(self::detail($body, $r->getStatusCode()));
		}
		return (string)$d['id'];
	}

	/** Stato del lavoro, oppure null se il convertitore non lo conosce (gia' cancellato o riavvio). */
	public function status(string $job): ?array {
		try {
			$r = $this->clientService->newClient()->get($this->url('/api/jobs/' . rawurlencode($job)), $this->opts());
		} catch (ConvertException $e) {
			throw $e;
		} catch (\Throwable $e) {
			throw new ConvertException($this->l->t('Converter not reachable: %s', [$e->getMessage()]));
		}
		if ($r->getStatusCode() === 404) {
			return null;
		}
		$d = json_decode((string)$r->getBody(), true);
		if ($r->getStatusCode() !== 200 || !is_array($d)) {
			throw new ConvertException($this->l->t('Unexpected response from the converter (HTTP %s)', [$r->getStatusCode()]));
		}
		return $d;
	}

	/** @return resource */
	public function download(string $job) {
		try {
			$r = $this->clientService->newClient()->get($this->url('/api/jobs/' . rawurlencode($job) . '/download'),
				$this->opts(['stream' => true, 'timeout' => 3600]));
		} catch (ConvertException $e) {
			throw $e;
		} catch (\Throwable $e) {
			throw new ConvertException($this->l->t('Converter not reachable: %s', [$e->getMessage()]));
		}
		if ($r->getStatusCode() !== 200) {
			throw new ConvertException($this->l->t('Downloading the result failed (HTTP %s)', [$r->getStatusCode()]));
		}
		$body = $r->getBody();
		if (!is_resource($body)) {
			$tmp = fopen('php://temp', 'w+');
			fwrite($tmp, (string)$body);
			rewind($tmp);
			return $tmp;
		}
		return $body;
	}

	public function delete(string $job): void {
		try {
			$this->clientService->newClient()->delete($this->url('/api/jobs/' . rawurlencode($job)), $this->opts());
		} catch (\Throwable $e) {
			// il convertitore cancella comunque i lavori vecchi da solo
		}
	}
}
