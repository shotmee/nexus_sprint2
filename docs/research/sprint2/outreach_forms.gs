/**
 * П1: две формы по docs/research/sprint2/outreach_schools.md.
 *
 * createTeenForm   — 5-секундный тест для подростков 14–17. Только с письменного согласия родителя
 *                    (его собирает школа или команда офлайн, форма лишь спрашивает, что оно есть).
 * createParentForm — анкета для родителей подростков 14–17: вопросы беседы из раздела 3 (сигнал родителю).
 *                    Запасной вариант, если созвониться не получается; в отчёте так и пишем.
 *
 * Работает в одном проекте Apps Script с five_second_form.gs: берёт оттуда buildPath_, addScreen_, findImage_,
 * IMAGE_FILES и IMAGE_WIDTH. Запуск — как там: выбрать функцию → «Выполнить» → ссылки в журнале.
 */

function createTeenForm() {
  const blobs = loadImages_();
  const title = 'Тест экрана банковского приложения (14–17 лет)';
  const form = FormApp.create(title);
  form
    .setDescription(
      'Студенческий проект для хакатона: проверяем, понятен ли подросткам один экран банковского приложения.\n\n' +
        'Займёт 5–10 минут. Это анонимно: мы не спрашиваем имя, школу и контакты, не спрашиваем о вашем личном опыте. ' +
        'Можно остановиться в любой момент.\n\n' +
        'Участвовать можно только с письменного согласия родителя.'
    )
    .setProgressBar(true)
    .setCollectEmail(false)
    .setAllowResponseEdits(false)
    .setShowLinkToRespondAgain(false)
    .setConfirmationMessage('Спасибо! Ответ записан.');

  const age = form
    .addMultipleChoiceItem()
    .setTitle('Сколько вам лет?')
    .setHelpText('Этот тест для 14–17 лет.')
    .setRequired(true);

  form.addPageBreakItem().setTitle('Согласие');
  const consent = form
    .addMultipleChoiceItem()
    .setTitle('Есть письменное согласие родителя, и вы сами согласны пройти тест?')
    .setHelpText('Без согласия родителя форма сразу завершится.')
    .setRequired(true);

  form.addPageBreakItem().setTitle('Перед началом');
  form
    .addMultipleChoiceItem()
    .setTitle('Вы раньше видели приложение «Старт» или участвовали в его разработке?')
    .setChoiceValues(['Нет', 'Да'])
    .setRequired(true);
  const order = form
    .addMultipleChoiceItem()
    .setTitle('В какой день месяца вы родились?')
    .setHelpText('Нужно только для того, чтобы случайно разделить участников на две группы.')
    .setRequired(true);

  const pathAB = buildPath_(form, 'A', 'B', blobs);
  const pathBA = buildPath_(form, 'B', 'A', blobs);

  const finalPage = form.addPageBreakItem().setTitle('Последний вопрос');
  form
    .addParagraphTextItem()
    .setTitle('Было ли на экранах что-то непонятное или странное? (необязательно)');
  pathBA.start.setGoToPage(finalPage);

  const go = FormApp.PageNavigationType;
  age.setChoices([
    age.createChoice('Младше 14', go.SUBMIT),
    age.createChoice('14', go.CONTINUE),
    age.createChoice('15', go.CONTINUE),
    age.createChoice('16', go.CONTINUE),
    age.createChoice('17', go.CONTINUE),
    age.createChoice('18 или больше', go.SUBMIT),
  ]);
  consent.setChoices([
    consent.createChoice('Да: родитель подписал согласие, и я согласен(-на)', go.CONTINUE),
    consent.createChoice('Нет', go.SUBMIT),
  ]);
  order.setChoices([
    order.createChoice('В чётный (2, 4, 6 … 30)', pathAB.start),
    order.createChoice('В нечётный (1, 3, 5 … 31)', pathBA.start),
  ]);

  linkSheetAndLog_(form, title);
}

function createParentForm() {
  const blobs = loadImages_();
  const title = 'Родителям подростков 14–17: что делать, если банк остановил перевод ребёнка';
  const form = FormApp.create(title);
  form
    .setDescription(
      'Студенческий проект для хакатона. Мы делаем прототип раздела банковского приложения для подростков: ' +
        'он объясняет, что делать, если через карту подростка пытаются провести чужие деньги.\n\n' +
        'Хотим понять, нужно ли родителям об этом знать и в каком виде. Займёт 7–10 минут.\n\n' +
        'Опрос анонимный: не спрашиваем имя, школу ребёнка и контакты. Результаты используем только в обобщённом виде.'
    )
    .setProgressBar(true)
    .setCollectEmail(false)
    .setAllowResponseEdits(false)
    .setShowLinkToRespondAgain(false)
    .setConfirmationMessage('Спасибо! Ответ записан.');

  const go = FormApp.PageNavigationType;
  const childAge = form
    .addMultipleChoiceItem()
    .setTitle('Сколько лет вашему ребёнку?')
    .setHelpText('Если детей несколько, выберите возраст ребёнка 14–17 лет.')
    .setRequired(true);
  childAge.setChoices([
    childAge.createChoice('14', go.CONTINUE),
    childAge.createChoice('15', go.CONTINUE),
    childAge.createChoice('16', go.CONTINUE),
    childAge.createChoice('17', go.CONTINUE),
    childAge.createChoice('У меня нет ребёнка 14–17 лет', go.SUBMIT),
  ]);

  // 1–2: как сейчас
  form.addPageBreakItem().setTitle('Как сейчас');
  form
    .addCheckboxItem()
    .setTitle('1. Как вы сейчас узнаёте о деньгах ребёнка?')
    .setChoiceValues([
      'Уведомления банка (детская карта, общий счёт)',
      'Ребёнок рассказывает сам',
      'Спрашиваю сам(а)',
      'Никак: это его деньги',
    ])
    .showOtherOption(true)
    .setRequired(true);
  form
    .addMultipleChoiceItem()
    .setTitle('2. Слышали ли вы, что подростков вербуют «принять деньги на карту и переслать дальше»?')
    .setChoiceValues(['Да, знаю подробно', 'Что-то слышал(а)', 'Нет, не слышал(а)'])
    .setRequired(true);
  form.addTextItem().setTitle('2а. Если слышали, то откуда? (необязательно)');

  // 3: экраны
  form
    .addPageBreakItem()
    .setTitle('Экраны')
    .setHelpText(
      'Представьте: вашему ребёнку на карту пришли деньги от незнакомого человека, и его попросили переслать их дальше. ' +
        'Он начал перевод, банк его остановил, и ребёнок нажал «Отменить перевод». Вот что он видит.'
    );
  form
    .addImageItem()
    .setTitle('Экран 1: банк остановил перевод')
    .setImage(blobs.intercept)
    .setWidth(IMAGE_WIDTH)
    .setAlignment(FormApp.Alignment.CENTER);
  form
    .addImageItem()
    .setTitle('Экран 2: после «Отменить перевод»')
    .setImage(blobs.B)
    .setWidth(IMAGE_WIDTH)
    .setAlignment(FormApp.Alignment.CENTER);
  form
    .addParagraphTextItem()
    .setTitle('3. Что здесь происходит? Что, по-вашему, сделал бы ваш ребёнок?')
    .setRequired(true);

  // 4–8: сигнал родителю
  form
    .addPageBreakItem()
    .setTitle('Уведомление родителю')
    .setHelpText('Представьте, что банк остановил такой перевод у вашего ребёнка.');
  form
    .addMultipleChoiceItem()
    .setTitle('4. Хотели бы вы об этом узнать?')
    .setChoiceValues(['Да, всегда', 'Да, но только если риск высокий', 'Нет', 'Затрудняюсь ответить'])
    .setRequired(true);
  form
    .addCheckboxItem()
    .setTitle('4а. Как вам удобнее узнать?')
    .setChoiceValues([
      'Уведомление в приложении банка',
      'СМС',
      'Звонок из банка',
      'Пусть расскажет сам ребёнок',
      'Никак',
    ])
    .showOtherOption(true)
    .setRequired(true);

  const notificationParts = [
    'Что банк остановил подозрительный перевод',
    'Сумма',
    'Получатель',
    'Что делать родителю',
    'Переписка ребёнка с отправителем',
    'Все траты ребёнка',
  ];
  form
    .addCheckboxItem()
    .setTitle('5. Что вы хотели бы увидеть в таком уведомлении?')
    .setChoiceValues(notificationParts)
    .showOtherOption(true)
    .setRequired(true);
  form
    .addCheckboxItem()
    .setTitle('5а. А чего в уведомлении точно быть не должно?')
    .setChoiceValues(notificationParts.concat(['Ничего из этого']))
    .showOtherOption(true)
    .setRequired(true);

  form
    .addMultipleChoiceItem()
    .setTitle('6. Допустим, ребёнок сам решает, сообщать ли вам. Как вы к этому относитесь?')
    .setChoiceValues([
      'Нормально, это его решение',
      'Нормально, но при высоком риске банк должен сообщить мне сам',
      'Против: я должен(-на) знать всегда',
      'Затрудняюсь ответить',
    ])
    .setRequired(true);
  form.addParagraphTextItem().setTitle('6а. Почему? (необязательно)');

  form
    .addParagraphTextItem()
    .setTitle('7. Что бы вы сделали первым делом, получив такое уведомление?')
    .setRequired(true);
  form
    .addParagraphTextItem()
    .setTitle('8. Что вас насторожило бы в такой функции? (необязательно)');

  linkSheetAndLog_(form, title);
}

function loadImages_() {
  const blobs = {};
  Object.keys(IMAGE_FILES).forEach(function (key) {
    blobs[key] = findImage_(IMAGE_FILES[key]);
  });
  return blobs;
}

function linkSheetAndLog_(form, title) {
  const sheet = SpreadsheetApp.create(title + ' (ответы)');
  form.setDestination(FormApp.DestinationType.SPREADSHEET, sheet.getId());
  Logger.log(title);
  Logger.log('Ссылка для участников: ' + form.getPublishedUrl());
  Logger.log('Редактировать форму: ' + form.getEditUrl());
  Logger.log('Таблица ответов: ' + sheet.getUrl());
}

/** Обе формы за один запуск. */
function createOutreachForms() {
  createTeenForm();
  createParentForm();
}
