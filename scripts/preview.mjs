#!/usr/bin/env node

import {spawnSync} from 'node:child_process'
import path from 'node:path'
import {fileURLToPath} from 'node:url'

import {normalizeVersion, toPythonVersion} from './release.mjs'

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const TARGET_ALIASES = {
    py: 'py',
    python: 'py',
    maven: 'maven',
    java: 'maven',
    npm: 'npm',
}

export function parsePreviewArgs(argv) {
    const options = {dryRun: false, noPush: false, help: false}
    const positional = []
    for (const arg of argv) {
        if (arg === '--help' || arg === '-h') options.help = true
        else if (arg === '--dry-run') options.dryRun = true
        else if (arg === '--no-push') options.noPush = true
        else if (arg.startsWith('-')) return {error: `unknown argument: ${arg}`}
        else positional.push(arg)
    }
    if (options.help) return {options, help: true}
    if (positional.length !== 2) {
        return {error: 'usage: node scripts/preview.mjs <py|maven|npm> <version> [--dry-run] [--no-push]'}
    }
    const [rawTarget, rawVersion] = positional
    const target = TARGET_ALIASES[rawTarget.toLowerCase()]
    if (!target) return {error: `invalid target: ${rawTarget}, expected py, maven or npm`}
    const normalized = normalizeVersion(rawVersion)
    if (!normalized.isPreview) {
        return {error: `preview version must be x.y.z-{a,b,rc}N (for example 3.4.4-rc1 or 3.4.4rc1), got: ${rawVersion}`}
    }
    return {target, version: normalized.version, pythonVersion: toPythonVersion(normalized.version), options}
}

export function buildPreviewTag(target, version) {
    return `preview-${target}-v${version}`
}

export function previewPublishHint(target, version, pythonVersion = toPythonVersion(version)) {
    if (target === 'py') {
        return [
            `pip install --pre open-admin-py`,
            `pip install open-admin-py==${pythonVersion}`,
        ]
    }
    if (target === 'maven') {
        return [`io.github.jiangood:open-admin:${version}`]
    }
    return [
        `npm install @jiangood/open-admin@next`,
        `npm install @jiangood/open-admin@${version}`,
    ]
}

export function usage() {
    console.log('')
    console.log('  open-admin preview publisher')
    console.log('')
    console.log('  Usage:')
    console.log('    node scripts/preview.mjs <py|maven|npm> <version> [--dry-run] [--no-push]')
    console.log('')
    console.log('  Examples:')
    console.log('    node scripts/preview.mjs py 3.4.4-rc1       # tag preview-py-v3.4.4-rc1 -> PyPI 3.4.4rc1')
    console.log('    node scripts/preview.mjs maven 3.4.4-rc1    # tag preview-maven-v3.4.4-rc1')
    console.log('    node scripts/preview.mjs npm 3.4.4-rc1      # tag preview-npm-v3.4.4-rc1 -> npm dist-tag next')
    console.log('')
    console.log('  Preview tags do not bump repository version files and only publish one ecosystem.')
    return 0
}

function git(cwd, args) {
    return spawnSync('git', args, {cwd, encoding: 'utf8'})
}

function fail(message) {
    console.error(`ERROR: ${message}`)
    return 1
}

export function main(argv = process.argv.slice(2), cwd = ROOT) {
    const parsed = parsePreviewArgs(argv)
    if (parsed.help) return usage()
    if (parsed.error) {
        console.error(`ERROR: ${parsed.error}`)
        usage()
        return 1
    }
    const {target, version, pythonVersion, options} = parsed
    const tag = buildPreviewTag(target, version)

    if (git(cwd, ['rev-parse', '--git-dir']).status !== 0) {
        return fail('not a git repository')
    }
    const branchResult = git(cwd, ['rev-parse', '--abbrev-ref', 'HEAD'])
    const branch = branchResult.status === 0 ? branchResult.stdout.trim() : 'unknown'
    const dirty = git(cwd, ['status', '--porcelain'])
    if (dirty.status !== 0) {
        return fail('cannot read git status')
    }
    if (dirty.stdout.trim()) {
        console.error('ERROR: workspace has uncommitted changes; commit or stash them before preview publish')
        console.error(dirty.stdout.trimEnd())
        return 1
    }
    if (git(cwd, ['rev-parse', '-q', '--verify', `refs/tags/${tag}`]).status === 0) {
        return fail(`local tag already exists: ${tag}`)
    }
    const remoteCheck = git(cwd, ['ls-remote', '--tags', '--refs', 'origin', `refs/tags/${tag}`])
    if (remoteCheck.status === 0 && remoteCheck.stdout.trim()) {
        return fail(`remote tag already exists: ${tag}`)
    }
    if (remoteCheck.status !== 0 && !options.noPush) {
        console.error('WARN: cannot check origin remote tags, push may still work')
    }

    const hintLines = previewPublishHint(target, version, pythonVersion)
    console.log(`target : ${target}`)
    console.log(`version: ${version}${target === 'py' ? ` (PyPI: ${pythonVersion})` : ''}`)
    console.log(`tag    : ${tag}`)
    console.log(`branch : ${branch}`)
    console.log(`commit : ${git(cwd, ['rev-parse', '--short', 'HEAD']).stdout.trim()}`)

    if (options.dryRun) {
        console.log('')
        console.log('[dry-run] would execute:')
        console.log(`  git tag -a ${tag} -m "preview ${target} ${version}"`)
        if (!options.noPush) console.log(`  git push origin refs/tags/${tag}`)
        console.log('[dry-run] no repository changes were made')
        return 0
    }

    const tagged = git(cwd, ['tag', '-a', tag, '-m', `preview ${target} ${version}`])
    if (tagged.status !== 0) {
        return fail(`git tag failed: ${(tagged.stderr || tagged.stdout || '').trim()}`)
    }
    console.log(`created tag ${tag}`)

    if (options.noPush) {
        console.log(`tag not pushed (--no-push); publish with: git push origin refs/tags/${tag}`)
    } else {
        const pushed = git(cwd, ['push', 'origin', `refs/tags/${tag}`])
        if (pushed.status !== 0) {
            console.error(`ERROR: git push failed; local tag ${tag} was kept`)
            console.error(`retry with: git push origin refs/tags/${tag}`)
            if ((pushed.stderr || '').trim()) console.error((pushed.stderr || '').trim())
            return 1
        }
        console.log(`pushed tag ${tag}; GitHub Actions will publish only ${target}`)
    }
    console.log('')
    console.log('publish hints:')
    for (const line of hintLines) console.log(`  ${line}`)
    return 0
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
    process.exit(main())
}
