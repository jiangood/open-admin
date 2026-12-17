import assert from 'node:assert/strict'
import test from 'node:test'

import {buildPreviewTag, parsePreviewArgs, previewPublishHint} from './preview.mjs'

test('parses preview target and version', () => {
    assert.deepEqual(parsePreviewArgs(['py', '3.4.4-rc1']), {
        target: 'py',
        version: '3.4.4-rc1',
        pythonVersion: '3.4.4rc1',
        options: {dryRun: false, noPush: false, help: false},
    })
    assert.equal(parsePreviewArgs(['maven', '3.4.4rc2']).version, '3.4.4-rc2')
    assert.equal(parsePreviewArgs(['npm', 'v3.4.4-b1']).target, 'npm')
    assert.match(parsePreviewArgs(['py', '3.4.4']).error, /preview version must be/)
    assert.match(parsePreviewArgs(['unknown', '3.4.4-rc1']).error, /invalid target/)
})

test('builds target-specific preview tags', () => {
    assert.equal(buildPreviewTag('py', '3.4.4-rc1'), 'preview-py-v3.4.4-rc1')
    assert.equal(buildPreviewTag('maven', '3.4.4-rc1'), 'preview-maven-v3.4.4-rc1')
    assert.equal(buildPreviewTag('npm', '3.4.4-rc1'), 'preview-npm-v3.4.4-rc1')
})

test('prints per-ecosystem install hints', () => {
    assert.equal(previewPublishHint('py', '3.4.4-rc1')[1], 'pip install open-admin-py==3.4.4rc1')
    assert.equal(previewPublishHint('maven', '3.4.4-rc1')[0], 'io.github.jiangood:open-admin:3.4.4-rc1')
    assert.equal(previewPublishHint('npm', '3.4.4-rc1')[0], 'npm install @jiangood/open-admin@next')
})
