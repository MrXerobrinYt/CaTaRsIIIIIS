async function resolveChannelMention(guild, configuredId, fallbackName) {
  let channel = null

  if (configuredId) {
    channel = await guild.channels.fetch(configuredId).catch(() => null)
  }

  if (!channel) {
    const channels = await guild.channels.fetch().catch(() => guild.channels.cache)
    channel = channels.find((item) => item.name?.toLowerCase() === fallbackName.toLowerCase()) || null
  }

  return channel ? `<#${channel.id}>` : `#${fallbackName}`
}

async function createPanelContent(guild, env = process.env) {
  const introChannel = await resolveChannelMention(
    guild,
    env.INTRO_CHANNEL_ID,
    'ознакомление'
  )
  const faqChannel = await resolveChannelMention(
    guild,
    env.FAQ_CHANNEL_ID,
    'faq-чсв'
  )

  return [
    '# Добро пожаловать в сообщество GUFF!',
    '',
    '> Чтобы получить свою роль, зарегистрируйтесь на нашем сервере. Это просто: выберите одну из кнопок:',
    '',
    '**SQUAD** — основной сервер. Здесь вы можете знакомиться, общаться, играть и весело проводить время.',
    '',
    '**RPM** — для тех, кто играет в отдельном проекте RPM roleplay. Если вы хотите участвовать и в SQUAD, и в RPM, не переживайте. Позже мы выделим вам отдельную роль.',
    '',
    '> ⚠️ **Внимание! Прежде чем зарегистрироваться, внимательно ознакомьтесь с информацией в каналах:**',
    '',
    introChannel,
    faqChannel,
    '',
    '## Желаем приятного времяпровождения в нашем сообществе!'
  ].join('\n')
}

module.exports = { createPanelContent, resolveChannelMention }
