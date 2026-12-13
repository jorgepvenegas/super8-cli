import './styles.css';

// The engine and studio load on demand so the first paint does not wait for them (L7).
async function start(): Promise<void> {
  const [{ findMissingFeatures }, { engine }, { mountStudio }] = await Promise.all([
    import('./engine/support'),
    import('./engine/presets'),
    import('./ui/studio'),
  ]);
  const [width, height] = engine.resolutions[engine.defaults.resolution];
  mountStudio(await findMissingFeatures(width, height));
}

void start();
