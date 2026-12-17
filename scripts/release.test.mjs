import assert from 'node:assert/strict'
import test from 'node:test'

import {
    computeNext,
    formatTimestamp,
    isWhitelistLine,
    normalizeVersion,
    parseArgs,
    readPythonVersion,
    toPythonVersion,
} from './release.mjs'
import {
    parseArgs as parseBumpArgs,
    replaceChildModuleVersion,
    replacePackageJsonVersion,
    replacePythonVersion,
    replaceRootPomVersion,
    toPythonVersion as bumpToPythonVersion,
} from './bump-version.mjs'

test('formats snapshot build timestamps in local time', () => {
    assert.equal(formatTimestamp(new Date(2026, 10, 25, 18, 6, 35)), '20261125180635')
})

test('normalizes release versions and tags', () => {
    assert.deepEqual(normalizeVersion('v3.1.3'), {
        version: '3.1.3',
        npmVersion: '3.1.3',
        displayVersion: '3.1.3',
        tag: 'v3.1.3',
        isSnapshot: false,
        isPreview: false,
        baseVersion: '3.1.3',
        snapshotBuild: null,
    })
})

test('normalizes preview versions for python and npm', () => {
    const hyphen = normalizeVersion('v3.4.4-rc1')
    assert.equal(hyphen.version, '3.4.4-rc1')
    assert.equal(hyphen.npmVersion, '3.4.4-rc1')
    assert.equal(hyphen.tag, 'v3.4.4-rc1')
    assert.equal(hyphen.isPreview, true)
    assert.equal(toPythonVersion('3.4.4-rc1'), '3.4.4rc1')
    const pep440 = normalizeVersion('3.4.4rc2')
    assert.equal(pep440.version, '3.4.4-rc2')
    assert.equal(pep440.tag, 'v3.4.4-rc2')
    assert.equal(pep440.isPreview, true)
})

test('normalizes snapshot versions and tags', () => {
    const result = normalizeVersion('3.4.0', true, new Date(2026, 10, 25, 18, 6, 35))
    assert.equal(result.version, '3.4.0-SNAPSHOT')
    assert.equal(result.npmVersion, '3.4.0-SNAPSHOT.20261125180635')
    assert.equal(result.tag, 'snapshot-v3.4.0-20261125180635')
    assert.equal(result.isSnapshot, true)
})

test('accepts an explicit SNAPSHOT version', () => {
    const result = normalizeVersion('3.4.0-SNAPSHOT', false, new Date(2026, 10, 25, 18, 6, 35))
    assert.equal(result.npmVersion, '3.4.0-SNAPSHOT.20261125180635')
    assert.equal(result.tag, 'snapshot-v3.4.0-20261125180635')
})

test('computes the next release versions', () => {
    assert.deepEqual(computeNext('v3.3.3', '3.3.4-SNAPSHOT'), {
        base: '3.3.3',
        patch: '3.3.4',
        minor: '3.4.0',
        major: '4.0.0',
    })
    assert.equal(computeNext('', '3.3.4-SNAPSHOT').base, '3.3.4')
})

test('checks the release workspace whitelist', () => {
    assert.equal(isWhitelistLine(' M pom.xml'), true)
    assert.equal(isWhitelistLine('M  web/package.json'), true)
    assert.equal(isWhitelistLine('M  python/src/open_admin/__init__.py'), true)
    assert.equal(isWhitelistLine(' M README.md'), false)
    assert.equal(isWhitelistLine('?? scripts/release.mjs'), false)
})

test('parses release command options', () => {
    const parsed = parseArgs(['3.4.0', '--snapshot', '--dry-run'])
    assert.equal(parsed.command, 'run')
    assert.equal(parsed.version, '3.4.0')
    assert.equal(parsed.options.snapshot, true)
    assert.equal(parsed.options.dryRun, true)
    assert.equal(parseArgs(['status']).command, 'status')
})

test('bump script validates Maven and npm versions', () => {
    assert.deepEqual(parseBumpArgs(['3.4.0-SNAPSHOT', '--npm-version', '3.4.0-SNAPSHOT.1']), {
        newVersion: '3.4.0-SNAPSHOT',
        npmVersion: '3.4.0-SNAPSHOT.1',
    })
    assert.match(parseBumpArgs(['3.4.0-SNAPSHOT.1']).error, /invalid Maven version/)
})

test('bump script accepts preview versions and normalizes to npm format', () => {
    assert.deepEqual(parseBumpArgs(['3.4.4rc1']), {
        newVersion: '3.4.4-rc1',
        npmVersion: '3.4.4-rc1',
    })
    assert.deepEqual(parseBumpArgs(['3.4.4b2']), {
        newVersion: '3.4.4-b2',
        npmVersion: '3.4.4-b2',
    })
})

test('root POM bump preserves the parent version', () => {
    const input = '<project><parent><version>4.1.2</version></parent><artifactId>open-admin</artifactId><version>3.3.4-SNAPSHOT</version></project>'
    const output = replaceRootPomVersion(input, '3.4.0-SNAPSHOT')
    assert.match(output, /<parent><version>4\.1\.2<\/version><\/parent>/)
    assert.match(output, /<artifactId>open-admin<\/artifactId><version>3\.4\.0-SNAPSHOT<\/version>/)
})

test('child POM bump only changes the parent version', () => {
    const input = '<project><parent><version>3.3.3</version></parent><dependencies><dependency><version>1.2.3</version></dependency></dependencies></project>'
    const output = replaceChildModuleVersion(input, '3.3.4')
    assert.match(output, /<parent><version>3\.3\.4<\/version><\/parent>/)
    assert.match(output, /<dependency><version>1\.2\.3<\/version>/)
})

test('package bump preserves formatting', () => {
    assert.equal(
        replacePackageJsonVersion('{\n  "version": "3.3.4-SNAPSHOT.1"\n}', '3.3.4-SNAPSHOT.2'),
        '{\n  "version": "3.3.4-SNAPSHOT.2"\n}',
    )
})

test('python version mapping uses PEP 440 dev releases', () => {
    assert.equal(toPythonVersion('3.4.3'), '3.4.3')
    assert.equal(toPythonVersion('3.4.3-SNAPSHOT'), '3.4.3.dev0')
    assert.equal(toPythonVersion('v3.4.3'), null)
    assert.equal(bumpToPythonVersion('3.4.3-SNAPSHOT'), '3.4.3.dev0')
    assert.equal(bumpToPythonVersion('3.4.4-rc1'), '3.4.4rc1')
    assert.equal(toPythonVersion('3.4.4-b2'), '3.4.4b2')
    assert.equal(
        replacePythonVersion('__version__ = "0.1.0"\n', '3.4.3.dev0'),
        '__version__ = "3.4.3.dev0"\n',
    )
})

test('reads the python package version from the repository', () => {
    assert.match(readPythonVersion(), /^\d+\.\d+\.\d+(?:\.dev\d+)?$/)
})
