// Runs the semantic-release engine with only the plugins named in the config.
// The `semantic-release` wrapper package also installs its default npm and
// GitHub plugins; the npm plugin brings the whole npm CLI and its bundled
// dependencies, which this repository never runs.
import semanticReleaseCore, {getLogger, resolveConfig, resolveEnvCi} from '@semantic-release/core';

export default async function semanticRelease(runtimeOptions = {}, {
  cwd = process.cwd(), env = process.env, stdout = process.stdout, stderr = process.stderr,
} = {}) {
  const envCi = resolveEnvCi({env, cwd});
  const logger = getLogger({stdout, stderr});
  const noCi = Boolean(runtimeOptions.noCi || runtimeOptions.ci === false);
  // The wrapper's CI guards: never release from a pull request, only dry-run outside CI.
  if (envCi.isCi && envCi.isPr && !noCi) {
    logger.log("This run was triggered by a pull request and therefore a new version won't be published.");
    return false;
  }
  let options = runtimeOptions;
  if (!envCi.isCi && !noCi && !runtimeOptions.dryRun) {
    logger.warn('This run was not triggered in a known CI environment, running in dry-run mode.');
    options = {...runtimeOptions, dryRun: true};
  }
  const context = {cwd, env, stdout, stderr, envCi, logger};
  const {options: resolved, plugins} = await resolveConfig(context, options, {buildPlugins: true});
  context.options = resolved;
  return semanticReleaseCore({context, plugins});
}
