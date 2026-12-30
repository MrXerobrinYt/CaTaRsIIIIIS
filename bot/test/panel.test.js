const test = require('node:test')
const assert = require('node:assert/strict')
const { createPanelContent } = require('../src/panel')

test('registration panel contains the exact GUFF welcome copy and channel links', () => {
  const content = createPanelContent()

  assert.match(content, /^# Добро пожаловать в сообщество GUFF!$/m)
  assert.match(content, /Чтобы получить свою роль, зарегистрируйтесь на нашем канале/)
  assert.match(content, /\*\*\x60SQUAD\x60\*\*/)
  assert.match(content, /\*\*\x60RPM\x60\*\*/)
  assert.match(content, /\x60\x60\x60ansi/)
  assert.match(content, /\u001b\[7;31m\u001b\[2;1;2mВнимание!/)
  assert.match(content, /\[\@ознакомление\]\(https:\/\/discord\.com\/channels\/1484455252806733854\/1574402652492669008\)/)
  assert.match(content, /\[\@faq-чсв\]\(https:\/\/discord\.com\/channels\/1484455252806733854\/1570705756314009661\)/)
  assert.match(content, /## Желаем приятного времяпровождения в нашем сообществе!$/)
})
