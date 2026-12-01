import { readFile, access } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
import { transformWithOxc } from 'vite';

const require = createRequire(import.meta.url);
const compiled = new Map();

async function moduleUrl(file) {
  if (compiled.has(file.href)) {
    return compiled.get(file.href);
  }

  let source = await readFile(file, 'utf8');

  // CSS is handled by Vite in production.
  source = source.replace(
    /^\s*import\s*['"][^'"]+\.css['"];?\s*$/gm,
    ''
  );

  const result = await transformWithOxc(
    source,
    file.pathname,
    { jsx: { runtime: 'classic' } }
  );

  let code = result.code;

  const imports = [
    ...code.matchAll(/from (['"])(.*?)\1/g)
  ];

  for (const match of imports) {
    const specifier = match[2];
    let url;

    if (specifier === 'react') {
      url = pathToFileURL(require.resolve('react')).href;

    } else if (
      file.pathname.endsWith('/PublicListingsAvailability.jsx') &&
      specifier === './Yerevan3DBuildingsMap.jsx'
    ) {
      // Browser-only map is not exercised by status SSR tests.
      url = 'data:text/javascript,export default function MapStub(){return null;}';

    } else if (specifier.startsWith('.')) {
      let target = new URL(specifier, file);

      try {
        await access(target);
      } catch {
        target = new URL(specifier + '.js', file);
        await access(target);
      }

      url = target.pathname.endsWith('.jsx')
        ? await moduleUrl(target)
        : target.href;

    } else {
      url = pathToFileURL(require.resolve(specifier)).href;
    }

    code = code.replace(match[0], `from '${url}'`);
  }

  if (
    code.includes('React.createElement') &&
    !/import\s+React\b/.test(code)
  ) {
    const reactUrl = pathToFileURL(
      require.resolve('react')
    ).href;

    code = `import React from '${reactUrl}';\n` + code;
  }

  const url = `data:text/javascript;base64,${Buffer.from(code).toString('base64')}`;

  compiled.set(file.href, url);

  return url;
}

export async function loadComponent(file) {
  return import(await moduleUrl(file));
}
