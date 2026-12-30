const test = require('node:test')
const assert = require('node:assert/strict')
const { createPanelContent, resolveChannelMention } = require('../src/panel')

test('registration panel links to channels by configured ID', async () => {
  const guild = {
    channels: {
      fetch: async (id) => {
        if (id === '123') return { id: '123', name: 'welcome' }
        if (id === '456') return { id: '456', name: 'faq' }
        return null
      },
      cache: []
    }
  }

  const content = await createPanelContent(guild, {
    INTRO_CHANNEL_ID: '123',
    FAQ_CHANNEL_ID: '456'
  })

  assert.match(content, /<#123>/)
  assert.match(content, /<#456>/)
  assert.match(content, /Добро пожаловать в сообщество GUFF/)
  assert.match(content, /\*\*SQUAD\*\*/)
  assert.match(content, /\*\*RPM\*\*/)
})

test('registration panel finds channels by name when IDs are not configured', async () => {
  const channels = [
    { id: '111', name: 'ознакомление' },
    { id: '222', name: 'faq-чсв' }
  ]
  const guild = { channels: { fetch: async () => channels, cache: channels } }

  assert.equal(await resolveChannelMention(guild, '', 'ознакомление'), '<#111>')
  assert.equal(await resolveChannelMention(guild, '', 'faq-чсв'), '<#222>')
})

test('registration panel falls back to readable channel names if channels are missing', async () => {
  const guild = { channels: { fetch: async () => [], cache: [] } }
  const content = await createPanelContent(guild, {})

  assert.match(content, /#ознакомление/)
  assert.match(content, /#faq-чсв/)
})
