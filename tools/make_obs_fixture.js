// Regenerates the fixture with Explorer's real exporter:
//   node tools/make_obs_fixture.js /path/to/MDM1.org > tests/fixtures/explorer-archive.json
const path = require('path');
const dir = path.resolve(process.argv[2], 'Explorer/research');
const StoreApi = require(path.join(dir, 'store.js'));
const Obs = require(path.join(dir, 'nova-obs.js'));

(async () => {
  const store = new StoreApi.Store(new StoreApi.MemoryBackend());
  await store.put('projects', { id: 'p1', name: 'مختبر الإشارات' });
  Obs.configureStore(store);
  await Obs.saveObservation({
    projectId: 'p1', title: 'قراءة تجريبية', modality: ['electrical'],
    source: { sensor: 'test-sensor' }, raw: { samples: [0.12, -3, 1e-7] },
    limitations: ['بيانات اختبار مصطنعة']
  });
  await Obs.saveDiscoveryResult({
    projectId: 'p1', prompt: 'اختبار محايد', response: 'ناتج تجريبي',
    provenance: { provider: 'test', model: 'fixture-1' }
  });
  console.log(JSON.stringify(await Obs.exportProject('p1'), null, 2));
})();
