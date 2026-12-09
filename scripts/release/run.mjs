// `npm run release`: the semantic-release command line without the wrapper
// package (see semantic.mjs). .releaserc.json configures the release.
import {inspect} from 'node:util';
import semanticRelease from './semantic.mjs';

// Like the semantic-release CLI, print a failure with secret environment
// values masked. Core masks its own output while the release runs, but
// configuration and plugin loading fail before that.
function masked(text, env = process.env) {
  const secrets = Object.entries(env)
    .filter(([name, value]) => name !== 'GOPRIVATE'
      && /token|password|credential|secret|private|key|auth|webhook/i.test(name) && value.trim().length >= 5)
    .flatMap(([, value]) => [value, encodeURI(value), encodeURIComponent(value),
      value.split(':').map(encodeURIComponent).join(':')]);
  return secrets.reduce((output, secret) => output.split(secret).join('[secure]'), text);
}

if (process.argv.length > 2) {
  console.error('npm run release takes no options: .releaserc.json configures the release.');
  process.exitCode = 1;
} else {
  try {
    await semanticRelease();
  } catch (error) {
    process.stderr.write(`${masked(inspect(error))}\n`);
    process.exitCode = 1;
  }
}
