/**
 * П3: онлайн-версия 5-секундного теста (docs/research/usability_sprint2.md) в Google Формах.
 *
 * Как запустить:
 * 1. Загрузить на свой Google Диск (в любую папку) три файла из docs/research/sprint2/img:
 *    intercept.png, after_cancel_A.png, after_cancel_B.png.
 *    after_cancel_B_return.png НЕ загружать: участникам его не показываем.
 * 2. https://script.google.com → «Новый проект» → вставить этот файл целиком вместо кода по умолчанию.
 * 3. Выбрать функцию createForm → «Выполнить» → разрешить доступ (Формы, Таблицы, Диск).
 * 4. Ссылки появятся в «Журнале выполнения»: ссылка для участников, ссылка на редактирование и таблица ответов.
 *
 * Как устроена форма (как в протоколе):
 * - возраст: если меньше 18, форма сразу завершается (подросткам 14–17 нужно согласие родителей, см. outreach_schools.md);
 * - вопрос «Видели раньше "Старт"?»: таких ответов в анализ не берём;
 * - порядок экранов: родился в чётный день → сначала A, потом B; в нечётный → B, потом A;
 * - каждый экран на отдельной странице, вопросы на следующей, где картинки уже нет;
 * - вопросы кодируются буквой экрана и номером показа: А1 — экран A показан первым, Б2 — экран B показан вторым.
 *   Для главного вывода берём только столбцы с «1».
 *
 * Ограничение онлайн-версии: 5 секунд никто не засекает, а в форме есть кнопка «Назад».
 * Поэтому участник сам отвечает, сколько смотрел на экран; ответы «дольше» и «возвращался» разбираем отдельно.
 */

const TITLE = 'Короткий тест: понятен ли экран банковского приложения';

const IMAGE_FILES = {
  intercept: 'intercept.png',
  A: 'after_cancel_A.png',
  B: 'after_cancel_B.png',
};

const IMAGE_WIDTH = 300;

function createForm() {
  const blobs = {};
  Object.keys(IMAGE_FILES).forEach(function (key) {
    blobs[key] = findImage_(IMAGE_FILES[key]);
  });

  const form = FormApp.create(TITLE);
  form
    .setDescription(
      'Студенческий проект для хакатона: проверяем, понятен ли один экран банковского приложения.\n\n' +
        'Займёт 3–5 минут. Опрос анонимный: не спрашиваем имя, почту и контакты. ' +
        'Результаты используем только в обобщённом виде («k из n человек»).\n\n' +
        'Участвовать можно с 18 лет.'
    )
    .setProgressBar(true)
    .setCollectEmail(false)
    .setAllowResponseEdits(false)
    .setShowLinkToRespondAgain(false)
    .setConfirmationMessage('Спасибо! Ответ записан.');

  // Страница 1: возраст. Варианты с переходами задаются ниже, когда созданы все страницы.
  const age = form
    .addMultipleChoiceItem()
    .setTitle('Сколько вам лет?')
    .setHelpText('Если вам меньше 18, форма сразу завершится. Спасибо за интерес!')
    .setRequired(true);

  // Страница 2: отсев и порядок экранов.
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

  // Ветка A→B заканчивается перед первой страницей ветки B→A, поэтому отсюда переходим сразу к последней странице.
  pathBA.start.setGoToPage(finalPage);

  age.setChoices([
    age.createChoice('Младше 18', FormApp.PageNavigationType.SUBMIT),
    age.createChoice('18', FormApp.PageNavigationType.CONTINUE),
    age.createChoice('19–22', FormApp.PageNavigationType.CONTINUE),
    age.createChoice('23 и старше', FormApp.PageNavigationType.CONTINUE),
  ]);

  // Протокол: чётные — A→B, нечётные — B→A.
  order.setChoices([
    order.createChoice('В чётный (2, 4, 6 … 30)', pathAB.start),
    order.createChoice('В нечётный (1, 3, 5 … 31)', pathBA.start),
  ]);

  const sheet = SpreadsheetApp.create(TITLE + ' (ответы)');
  form.setDestination(FormApp.DestinationType.SPREADSHEET, sheet.getId());

  Logger.log('Ссылка для участников: ' + form.getPublishedUrl());
  Logger.log('Редактировать форму: ' + form.getEditUrl());
  Logger.log('Таблица ответов: ' + sheet.getUrl());
}

/** Одна ветка: ситуация → первый экран → вопросы → второй экран → вопросы. */
function buildPath_(form, first, second, blobs) {
  const start = form
    .addPageBreakItem()
    .setTitle('Ситуация')
    .setHelpText(
      'Представьте: вам на карту пришли деньги от незнакомого человека, и вас попросили переслать их дальше. ' +
        'Вы начали перевод, банк его остановил, и вы нажали «Отменить перевод».'
    );
  form
    .addImageItem()
    .setTitle('Экран, на котором банк остановил перевод')
    .setImage(blobs.intercept)
    .setWidth(IMAGE_WIDTH)
    .setAlignment(FormApp.Alignment.CENTER);
  form
    .addSectionHeaderItem()
    .setTitle('Дальше: экран на 5 секунд')
    .setHelpText(
      'На следующей странице будет экран, который вы видите после отмены. ' +
        'Посмотрите на него примерно 5 секунд и сразу нажмите «Далее». ' +
        'Не возвращайтесь назад: нам важно первое впечатление.'
    );

  addScreen_(form, first, 1, blobs);
  addScreen_(form, second, 2, blobs);

  return { start: start };
}

/** Страница с экраном и страница с вопросами к нему. */
function addScreen_(form, letter, position, blobs) {
  const ru = letter === 'A' ? 'А' : 'Б';
  const code = ru + position; // А1, Б2…

  form
    .addPageBreakItem()
    .setTitle('Экран ' + ru + ' (' + position + ' из 2)')
    .setHelpText(
      position === 1
        ? 'Смотрите примерно 5 секунд, затем нажмите «Далее».'
        : 'Теперь другой вариант того же момента: банк остановил перевод, вы нажали «Отменить перевод». ' +
            'Снова примерно 5 секунд, затем «Далее».'
    );
  form
    .addImageItem()
    .setImage(blobs[letter])
    .setWidth(IMAGE_WIDTH)
    .setAlignment(FormApp.Alignment.CENTER);

  form
    .addPageBreakItem()
    .setTitle('Экран ' + ru + ': вопросы')
    .setHelpText('Отвечайте по памяти и своими словами. Правильных ответов нет.');

  form
    .addParagraphTextItem()
    .setTitle(code + '. Что сейчас с деньгами на вашей карте?')
    .setRequired(true);
  form
    .addParagraphTextItem()
    .setTitle(code + '. Что вы сделаете дальше в первую очередь?')
    .setRequired(true);
  if (letter === 'B') {
    form
      .addParagraphTextItem()
      .setTitle(code + '. Что произойдёт, если нажать главную кнопку на этом экране?')
      .setRequired(true);
  }
  form
    .addScaleItem()
    .setTitle(code + '. Насколько понятно, что делать дальше?')
    .setBounds(1, 5)
    .setLabels('Совсем непонятно', 'Полностью понятно')
    .setRequired(true);
  form
    .addMultipleChoiceItem()
    .setTitle(code + '. Сколько примерно вы смотрели на экран?')
    .setChoiceValues(['Около 5 секунд', 'Заметно дольше', 'Возвращался(-ась) к нему кнопкой «Назад»'])
    .setRequired(true);
}

function findImage_(name) {
  const files = DriveApp.getFilesByName(name);
  if (!files.hasNext()) {
    throw new Error(
      'На Google Диске нет файла ' + name + '. Загрузите его из docs/research/sprint2/img и запустите снова.'
    );
  }
  return files.next().getBlob();
}
