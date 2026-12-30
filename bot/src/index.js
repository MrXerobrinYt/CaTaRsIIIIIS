require('dotenv').config()
const fs = require('fs')
const path = require('path')

const {
  ActionRowBuilder,
  Client,
  Events,
  GatewayIntentBits,
  ModalBuilder,
  Partials,
  PermissionsBitField,
  TextInputBuilder,
  TextInputStyle,
  ButtonBuilder,
  ButtonStyle,
  EmbedBuilder,
  REST,
  Routes,
  SlashCommandBuilder,
  MessageFlags
} = require('discord.js')

const requiredEnvironment = [
  'DISCORD_TOKEN',
  'CLIENT_ID',
  'GUILD_ID',
  'ROLE_ID',
  'APPROVED_ROLE_ID',
  'APPLICATION_CHANNEL_ID'
]
const missingEnvironment = requiredEnvironment.filter((name) => !process.env[name])

if (missingEnvironment.length > 0) {
  throw new Error(`Не заданы переменные окружения: ${missingEnvironment.join(', ')}`)
}

const GUILD_ID = process.env.GUILD_ID
const ROLE_ID = process.env.ROLE_ID
const APPROVED_ROLE_ID = process.env.APPROVED_ROLE_ID
const APPLICATION_CHANNEL_ID = process.env.APPLICATION_CHANNEL_ID

// --- Постоянное хранение анкет (файл pending_applications.json) ---
const STORAGE_DIR = process.env.BOT_DATA_DIR || path.join(process.env.DATA_DIR || '/app/data', 'bot')
fs.mkdirSync(STORAGE_DIR, { recursive: true })
const STORAGE_FILE = path.join(STORAGE_DIR, 'pending_applications.json')

function loadPendingApplications() {
  try {
    if (fs.existsSync(STORAGE_FILE)) {
      const raw = fs.readFileSync(STORAGE_FILE, 'utf8')
      const data = JSON.parse(raw)
      return new Map(Object.entries(data))
    }
  } catch (error) {
    console.error('Не удалось загрузить хранилище анкет:', error.message)
  }
  return new Map()
}

function savePendingApplications(map) {
  try {
    const data = Object.fromEntries(map)
    const temporaryFile = STORAGE_FILE + '.tmp'
    fs.writeFileSync(temporaryFile, JSON.stringify(data, null, 2), { encoding: 'utf8', mode: 0o600 })
    fs.renameSync(temporaryFile, STORAGE_FILE)
  } catch (error) {
    console.error('Не удалось сохранить хранилище анкет:', error.message)
  }
}

const pendingApplications = loadPendingApplications()

// Сохраняем при выходе из процесса
process.on('exit', () => savePendingApplications(pendingApplications))
process.on('SIGINT', () => {
  savePendingApplications(pendingApplications)
  process.exit(0)
})
process.on('SIGTERM', () => {
  savePendingApplications(pendingApplications)
  process.exit(0)
})

const client = new Client({
  intents: [GatewayIntentBits.Guilds, GatewayIntentBits.GuildMembers],
  partials: [Partials.Channel]
})

const panelCommand = new SlashCommandBuilder()
  .setName('panel')
  .setDescription('Показывает панель с ролью и анкетой')
  .setDefaultMemberPermissions(PermissionsBitField.Flags.ManageGuild.toString())
  .toJSON()

const roleButtonId = 'give_member_role'
const formButtonId = 'open_application_form'
const applicationModalId = 'member_application'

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

async function createPanelContent(guild) {
  const introChannel = await resolveChannelMention(
    guild,
    process.env.INTRO_CHANNEL_ID,
    'ознакомление'
  )
  const faqChannel = await resolveChannelMention(
    guild,
    process.env.FAQ_CHANNEL_ID,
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
  ].join('\\n')
}

function createPanelComponents() {
  return [
    new ActionRowBuilder().addComponents(
      new ButtonBuilder()
        .setCustomId(roleButtonId)
        .setLabel('SQUAD')
        .setStyle(ButtonStyle.Primary),
      new ButtonBuilder()
        .setCustomId(formButtonId)
        .setLabel('RPM')
        .setStyle(ButtonStyle.Success)
    )
  ]
}

function createApplicationModal() {
  return new ModalBuilder()
    .setCustomId(applicationModalId)
    .setTitle('Анкета участника')
    .addComponents(
      new ActionRowBuilder().addComponents(
        new TextInputBuilder()
          .setCustomId('nickname')
          .setLabel('Ваш Nickname')
          .setStyle(TextInputStyle.Short)
          .setRequired(true)
          .setMaxLength(100)
      ),
      new ActionRowBuilder().addComponents(
        new TextInputBuilder()
          .setCustomId('rpm')
          .setLabel('ИФ на RPM')
          .setStyle(TextInputStyle.Short)
          .setRequired(true)
          .setMaxLength(100)
      ),
      new ActionRowBuilder().addComponents(
        new TextInputBuilder()
          .setCustomId('referrer')
          .setLabel('Откуда вы узнали о данном сообществе?')
          .setStyle(TextInputStyle.Paragraph)
          .setRequired(true)
          .setMaxLength(1000)
      ),
      new ActionRowBuilder().addComponents(
        new TextInputBuilder()
          .setCustomId('passport')
          .setLabel('Паспорт на imgure')
          .setStyle(TextInputStyle.Short)
          .setRequired(true)
          .setMaxLength(500)
      )
    )
}

async function registerCommands() {
  const rest = new REST({ version: '10' }).setToken(process.env.DISCORD_TOKEN)
  await rest.put(
    Routes.applicationGuildCommands(process.env.CLIENT_ID, GUILD_ID),
    { body: [panelCommand] }
  )
}

client.once(Events.ClientReady, async (readyClient) => {
  await registerCommands()
  console.log(`Бот запущен как ${readyClient.user.tag}`)
  console.log(`Загружено pending анкет: ${pendingApplications.size}`)
})

client.on(Events.InteractionCreate, async (interaction) => {
  try {
    // --- Слэш-команда /panel ---
    if (interaction.isChatInputCommand() && interaction.commandName === 'panel') {
      await interaction.deferReply()
      const content = await createPanelContent(interaction.guild)
      await interaction.editReply({
        content,
        components: createPanelComponents()
      })
      return
    }

    // --- Кнопка выдачи роли "Squad" (5. не дублировать роль) ---
    if (interaction.isButton() && interaction.customId === roleButtonId) {
      await interaction.deferReply({ flags: MessageFlags.Ephemeral })
      const role = await interaction.guild.roles.fetch(ROLE_ID)

      if (!role) {
        await interaction.editReply({ content: 'Роль не найдена. Проверьте ROLE_ID.', flags: MessageFlags.Ephemeral })
        return
      }

      if (role.managed) {
        await interaction.editReply({ content: 'Эту роль нельзя выдать вручную.', flags: MessageFlags.Ephemeral })
        return
      }

      if (interaction.member.roles.cache.has(role.id)) {
        await interaction.editReply({ content: `У вас уже есть роль ${role}.`, flags: MessageFlags.Ephemeral })
        return
      }

      await interaction.member.roles.add(role)
      await interaction.editReply({ content: `Роль ${role} выдана.`, flags: MessageFlags.Ephemeral })
      return
    }

    // --- Кнопка открытия анкеты "RPM" ---
    if (interaction.isButton() && interaction.customId === formButtonId) {
      // 2. проверка на дубликат анкеты (уже есть pending от этого пользователя)
      const existingAppId = [...pendingApplications.entries()].find(
        ([, app]) => app.userId === interaction.user.id
      )

      if (existingAppId) {
        await interaction.reply({
          content: 'У вас уже есть анкета на рассмотрении. Дождитесь решения администрации.',
          flags: MessageFlags.Ephemeral
        })
        return
      }

      await interaction.showModal(createApplicationModal())
      return
    }

    // --- Отправка заполненной анкеты (2. валидация полей) ---
    if (interaction.isModalSubmit() && interaction.customId === applicationModalId) {
      await interaction.deferReply({ flags: MessageFlags.Ephemeral })
      const applicationChannel = await interaction.guild.channels.fetch(APPLICATION_CHANNEL_ID)

      if (!applicationChannel || !applicationChannel.isTextBased()) {
        await interaction.editReply({ content: 'Канал для анкет не найден.', flags: MessageFlags.Ephemeral })
        return
      }

      const nickname = interaction.fields.getTextInputValue('nickname').trim()
      const rpm = interaction.fields.getTextInputValue('rpm').trim()
      const referrer = interaction.fields.getTextInputValue('referrer').trim()
      const passport = interaction.fields.getTextInputValue('passport').trim()

      // 2. валидация паспорта: должна быть ссылка на imgur.com
      const imgurRegex = /^https?:\/\/(i\.)?imgur\.com\/.+/i
      if (!imgurRegex.test(passport)) {
        await interaction.editReply({
          content: 'Поле «Паспорт на imgure» должно содержать ссылку на Imgur (например, https://imgur.com/xxxx или https://i.imgur.com/xxxx).',
          flags: MessageFlags.Ephemeral
        })
        return
      }

      const applicationEmbed = new EmbedBuilder()
        .setTitle('Новая анкета')
        .setColor(0x5865f2)
        .setAuthor({ name: interaction.user.tag, iconURL: interaction.user.displayAvatarURL() })
        .addFields(
          { name: 'Nickname', value: nickname },
          { name: 'ИФ на RPM', value: rpm },
          { name: 'Откуда вы узнали о сообществе', value: referrer },
          { name: 'Паспорт на imgure', value: passport },
          { name: 'Пользователь', value: `<@${interaction.user.id}>` },
          { name: 'Статус', value: 'Ожидает рассмотрения' }
        )
        .setTimestamp()

      const sent = await applicationChannel.send({ embeds: [applicationEmbed] })

      pendingApplications.set(sent.id, {
        userId: interaction.user.id,
        nickname,
        rpm,
        referrer,
        passport,
        messageId: sent.id,
        channelId: applicationChannel.id,
        createdAt: new Date().toISOString()
      })
      savePendingApplications(pendingApplications)

      await sent.edit({
        components: [
          new ActionRowBuilder().addComponents(
            new ButtonBuilder()
              .setCustomId(`approve_${sent.id}`)
              .setLabel('Одобрить')
              .setStyle(ButtonStyle.Success),
            new ButtonBuilder()
              .setCustomId(`reject_${sent.id}`)
              .setLabel('Отклонить')
              .setStyle(ButtonStyle.Danger)
          )
        ]
      })

      await interaction.editReply({ content: 'Анкета отправлена администрации.', flags: MessageFlags.Ephemeral })
      return
    }

    // --- Одобрение / отклонение анкеты администратором (1, 3) ---
    if (
      interaction.isButton() &&
      (interaction.customId.startsWith('approve_') || interaction.customId.startsWith('reject_'))
    ) {
      await interaction.deferReply({ flags: MessageFlags.Ephemeral })
      const [action, messageId] = interaction.customId.split('_')
      const app = pendingApplications.get(messageId)

      if (!app) {
        await interaction.editReply({ content: 'Анкета не найдена или уже обработана.', flags: MessageFlags.Ephemeral })
        return
      }

      if (!interaction.memberPermissions?.has(PermissionsBitField.Flags.Administrator)) {
        await interaction.editReply({ content: 'Недостаточно прав для обработки анкет.', flags: MessageFlags.Ephemeral })
        return
      }

      const guild = interaction.guild
      const member = await guild.members.fetch(app.userId).catch(() => null)

      if (!member) {
        await interaction.editReply({ content: 'Пользователь не найден на сервере.', flags: MessageFlags.Ephemeral })
        return
      }

      if (action === 'approve') {
        const role = await guild.roles.fetch(APPROVED_ROLE_ID)

        if (!role) {
          await interaction.editReply({ content: 'Роль одобрения не найдена. Проверьте APPROVED_ROLE_ID.', flags: MessageFlags.Ephemeral })
          return
        }

        let nicknameChanged = false
        let nicknameError = null

        try {
          await member.roles.add(role)
          try {
            await member.setNickname(`${app.nickname} | ${app.rpm}`)
            nicknameChanged = true
          } catch (nickError) {
            // 1. gracefully: если нет прав на смену ника — роль всё равно выдаём, но предупреждаем
            nicknameError = nickError.message
            console.error(`Не удалось сменить ник пользователю ${app.userId}:`, nickError.message)
          }
        } catch (error) {
          console.error('Ошибка при выдаче роли:', error)
          await interaction.editReply({ content: 'Не удалось выдать роль. Проверьте права бота (Manage Roles).', flags: MessageFlags.Ephemeral })
          return
        }

        const updatedEmbed = new EmbedBuilder()
          .setTitle('Анкета одобрена')
          .setColor(0x00ff00)
          .setAuthor({ name: interaction.user.tag, iconURL: interaction.user.displayAvatarURL() })
          .addFields(
            { name: 'Nickname', value: app.nickname },
            { name: 'ИФ на RPM', value: app.rpm },
            { name: 'Откуда вы узнали о сообществе', value: app.referrer },
            { name: 'Паспорт на imgure', value: app.passport },
            { name: 'Пользователь', value: `<@${app.userId}>` },
            { name: 'Статус', value: 'Одобрено' },
            { name: 'Одобрил', value: `<@${interaction.user.id}>` },
            { name: 'Никнейм изменён', value: nicknameChanged ? 'Да' : `Нет (${nicknameError || 'нет прав'})` }
          )
          .setTimestamp()

        await interaction.message.edit({ embeds: [updatedEmbed], components: [] })

        // 3. уведомление пользователю в ЛС
        try {
          await member.send(
            `✅ Ваша анкета одобрена!\n` +
            `Роль: ${role}\n` +
            `Никнейм: \`${app.nickname} | ${app.rpm}\`${nicknameChanged ? '' : '\n⚠️ Никнейм не удалось изменить автоматически — обратитесь к администрации.'}`
          )
        } catch (dmError) {
          console.error(`Не удалось отправить ЛС пользователю ${app.userId}:`, dmError.message)
        }

        await interaction.editReply({
          content: `Пользователю <@${app.userId}> выдана роль ${role} и установлен никнейм \`${app.nickname} | ${app.rpm}\`.${nicknameChanged ? '' : ' Никнейм не изменён (нет прав Manage Nicknames).'}`,
          flags: MessageFlags.Ephemeral
        })
      } else {
        const updatedEmbed = new EmbedBuilder()
          .setTitle('Анкета отклонена')
          .setColor(0xff0000)
          .setAuthor({ name: interaction.user.tag, iconURL: interaction.user.displayAvatarURL() })
          .addFields(
            { name: 'Nickname', value: app.nickname },
            { name: 'ИФ на RPM', value: app.rpm },
            { name: 'Пользователь', value: `<@${app.userId}>` },
            { name: 'Статус', value: 'Отклонено' },
            { name: 'Отклонил', value: `<@${interaction.user.id}>` }
          )
          .setTimestamp()

        await interaction.message.edit({ embeds: [updatedEmbed], components: [] })

        // 3. уведомление пользователю в ЛС об отклонении
        try {
          await member.send('❌ Ваша анкета была отклонена администрацией.')
        } catch (dmError) {
          console.error(`Не удалось отправить ЛС пользователю ${app.userId}:`, dmError.message)
        }

        await interaction.editReply({ content: `Анкета пользователя <@${app.userId}> отклонена.`, flags: MessageFlags.Ephemeral })
      }

      pendingApplications.delete(messageId)
      savePendingApplications(pendingApplications)
      return
    }

  } catch (error) {
    if (error.code === 10062) {
      console.error('Взаимодействие истекло (10062):', error.message)
      return
    }

    console.error('Ошибка обработки взаимодействия:', error)

    const response = { content: 'Произошла ошибка. Попробуйте ещё раз.', flags: MessageFlags.Ephemeral }
    if (interaction.replied || interaction.deferred) {
      await interaction.followUp(response).catch(() => {})
    } else {
      await interaction.reply(response).catch(() => {})
    }
  }
})

client.login(process.env.DISCORD_TOKEN)
