import { access, readdir, readFile, writeFile } from 'node:fs/promises';
import { homedir } from 'node:os';
import { dirname, join, relative, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const sourceDirectory = new URL('../source/', import.meta.url);
const backupDirectory = new URL('backup/', sourceDirectory);
const stylesheet = new URL('slides.css', import.meta.url);

async function loadMarked() {
  try {
    return await import('marked');
  } catch (error) {
    if (error.code !== 'ERR_MODULE_NOT_FOUND') throw error;
    const pointer = join(homedir(), '.cache', 'codex-runtimes', 'codex-primary-runtime', 'selected-framework');
    try {
      const runtime = (await readFile(pointer, 'utf8')).trim();
      const entry = join(runtime, 'dependencies', 'node', 'node_modules', 'marked', 'lib', 'marked.esm.js');
      const bundled = await readFile(entry);
      return await import('data:text/javascript;base64,' + bundled.toString('base64'));
    } catch (cause) {
      throw new Error('Для сборки установите Marked по инструкции из README.md.', { cause });
    }
  }
}

function escapeHtml(text) {
  return text.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;').replaceAll("'", '&#39;');
}

const javaKeywords = new Set((
  'abstract assert boolean break byte case catch char class const continue default do double else enum extends ' +
  'final finally float for goto if implements import instanceof int interface long native new non-sealed package ' +
  'permits private protected public record return sealed short static strictfp super switch synchronized this ' +
  'throw throws transient try var void volatile while yield true false null'
).split(' '));
const javaTokens = /(?<comment>\/\/[^\r\n]*|\/\*[\s\S]*?\*\/)|(?<string>"""(?:\\[\s\S]|(?!""")[^\\])*"""|"(?:\\.|[^"\\\r\n])*"|'(?:\\.|[^'\\\r\n])*')|(?<annotation>@[\p{ID_Start}_$][\p{ID_Continue}.$]*)|(?<number>\d[\d_]*(?:\.\d[\d_]*)?(?:[eE][+-]?[\d_]+)?[fFdDlL]?)|(?<word>non-sealed\b|[\p{ID_Start}_$][\p{ID_Continue}$]*)/gu;

function highlightJava(code) {
  let html = '';
  let offset = 0;
  for (const match of code.matchAll(javaTokens)) {
    const [value] = match;
    const { comment, string, annotation, number, word } = match.groups;
    let style;
    if (comment) style = 'comment';
    else if (string) style = 'string';
    else if (annotation) style = 'annotation';
    else if (number) style = 'number';
    else if (javaKeywords.has(word)) style = 'keyword';
    else if (/^\p{Lu}/u.test(word)) style = 'type';
    html += escapeHtml(code.slice(offset, match.index));
    html += style ? '<span class="java-' + style + '">' + escapeHtml(value) + '</span>' : escapeHtml(value);
    offset = match.index + value.length;
  }
  return html + escapeHtml(code.slice(offset));
}

const { Marked } = await loadMarked();
const markdown = new Marked({
  renderer: {
    html({ text }) {
      return escapeHtml(text);
    },
    code({ text, lang }) {
      if (lang?.trim().toLowerCase() !== 'java') return false;
      return '<pre class="java-code"><code class="language-java">' + highlightJava(text) + '</code></pre>' + '\n';
    },
  },
});

function parseSlide(file, source, cover) {
  const frontMatter = source.match(/^\uFEFF?---\r?\n([\s\S]*?)\r?\n---\r?\n/);
  if (!frontMatter) throw new Error(file + ': требуется front matter');
  const duration = Number(frontMatter[1].match(/^duration_seconds:\s*(\d+)\s*$/m)?.[1] ?? 0);
  const section = frontMatter[1].match(/^section: *"([^"\r\n]+)" *$/m)?.[1];
  if (!Number.isSafeInteger(duration) || !section) {
    throw new Error(file + ': проверьте duration_seconds и section');
  }

  const tokens = markdown.lexer(source.slice(frontMatter[0].length));
  const title = tokens.find((token) => token.type !== 'space');
  if (title?.type !== 'heading' || title.depth !== 1) {
    throw new Error(file + ': требуется заголовок первого уровня');
  }
  const sections = new Map();
  let current;
  for (const token of tokens.slice(tokens.indexOf(title) + 1)) {
    if (token.type === 'heading' && token.depth === 2) {
      if (sections.has(token.text)) throw new Error(file + ': повтор заголовка ' + token.text);
      sections.set(token.text, []);
      current = sections.get(token.text);
    } else if (current) {
      current.push(token);
    } else if (token.type !== 'space') {
      throw new Error(file + ': поместите текст после заголовка раздела');
    }
  }

  const body = sections.get('Слайд') ?? [];
  const visuals = sections.get('Визуал') ?? [];
  const figures = visuals.filter(isStandaloneImage);
  const layout = frontMatter[1].match(/^layout: *"(emblems|sequence|comparison|statement|agent-reveal|question|logo-reveal|annotated-code|byte-buddy|agent-modules|meme|trace-centered|compact-list|numbered-list|problem-answer|compact-table)" *$/m)?.[1];
  const titleOnly = ['statement', 'agent-reveal', 'question'].includes(layout);
  if (!cover && !titleOnly && !figures.length && !body.some((token) => token.type !== 'space')) {
    throw new Error(file + ': раздел «Слайд» пуст');
  }
  return {
    file,
    output: file.replace(/\.md$/, '.html'),
    title,
    section,
    layout,
    showSection: !/^show_section: false\s*$/m.test(frontMatter[1]),
    duration,
    body,
    figures,
    details: [...sections].filter(([name]) => name !== 'Слайд').map(([name, content]) => [
      name, name === 'Визуал' ? content.filter((token) => !isStandaloneImage(token)) : content,
    ]),
  };
}

function isStandaloneImage(token) {
  return token.type === 'paragraph' && token.tokens.length === 1 && token.tokens[0].type === 'image';
}

function relativeHref(from, to) {
  return relative(dirname(fileURLToPath(from)), fileURLToPath(to)).split(sep).join('/');
}

async function resolveLinks(slide, slideLinks) {
  const source = new URL(slide.file, sourceDirectory);
  const localTargets = new Set();
  markdown.walkTokens([slide.title, ...slide.body, ...slide.figures, ...slide.details.flatMap(([, content]) => content)], (token) => {
    if (token.type !== 'link' && token.type !== 'image') return;
    const href = token.href.trim();
    if (href.startsWith('#')) return;
    if (/^(https?:|mailto:)/i.test(href)) {
      if (token.type === 'image') throw new Error(slide.file + ': сохраните изображение в репозитории');
      return;
    }
    if (/^(?:[a-z][a-z0-9+.-]*:|[\\/])/i.test(href)) {
      throw new Error(slide.file + ': требуется относительный путь: ' + href);
    }

    const target = new URL(href, source);
    const localFile = new URL(target);
    localFile.hash = '';
    localFile.search = '';
    const slideLink = token.type === 'link' && slideLinks.get(localFile.href);
    if (slideLink) token.href = relativeHref(source, slideLink) + target.search + target.hash;
    localTargets.add(localFile);
  });
  for (const target of localTargets) {
    try {
      await access(target);
    } catch (cause) {
      throw new Error(slide.file + ': путь не найден: ' + fileURLToPath(target), { cause });
    }
  }
}

function clock(seconds) {
  return Math.floor(seconds / 60) + ':' + String(seconds % 60).padStart(2, '0');
}

function renderPage(slide, index, slides) {
  const active = index >= 0;
  const previous = slides[index - 1];
  const next = slides[index + 1];
  const cover = index === 0;
  const title = slide.layout === 'logo-reveal' ? '' : markdown.parser([slide.title]);
  const body = markdown.parser(slide.body);
  const figures = slide.figures.map((figure) => '<figure>' + markdown.parser([figure]) + '</figure>').join('\n');
  const slideBody = body || figures ? '      <div class="slide-body' + (figures ? ' with-figure' : '') + '">\n'
    + '        <div class="copy">\n' + body + '        </div>\n'
    + (figures ? '        <div class="figures">\n' + figures + '\n        </div>\n' : '')
    + '      </div>\n' : '';
  const details = slide.details.filter(([, tokens]) => tokens.some((token) => token.type !== 'space'))
    .map(([name, tokens]) => '    <h2>' + escapeHtml(name) + '</h2>\n' + markdown.parser(tokens)).join('');
  const contents = cover ? '<section id="contents" class="contents" aria-labelledby="contents-title">\n'
    + '  <h2 id="contents-title">Содержание</h2>\n  <ol>\n'
    + slides.map((entry) => '    <li><a href="' + entry.output + '">' + escapeHtml(entry.title.text)
      + '</a>' + (entry.duration ? '<span> ' + clock(entry.start) + '–'
        + clock(entry.start + entry.duration) + '</span>' : '') + '</li>').join('\n')
    + '\n  </ol>\n</section>\n' : '';
  const navigation = active ? '  <nav class="navigation" aria-label="Навигация по слайдам">\n    ' + [
    '<a href="' + slides[0].output + '#contents">Содержание</a>',
    previous ? '<a rel="prev" href="' + previous.output + '">← Назад</a>' : '',
    next ? '<a rel="next" href="' + next.output + '">Далее →</a>' : '',
  ].filter(Boolean).join('\n    ')
    + '\n    <span class="position">' + (index + 1) + ' / ' + slides.length + '</span>\n  </nav>\n' : '';
  const speakerTime = active && slide.duration ? ' <span>' + clock(slide.start) + '–'
    + clock(slide.start + slide.duration) + '</span>' : '';
  const css = relativeHref(new URL(slide.output, sourceDirectory), stylesheet);

  return '<!doctype html>\n'
    + '<!-- Сгенерировано из ' + slide.file + ' -->\n'
    + '<html lang="ru">\n<head>\n'
    + '  <meta charset="utf-8">\n  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
    + '  <meta name="description" content="Слайд доклада о наблюдаемости Java">\n'
    + '  <title>' + escapeHtml(slide.title.text) + '</title>\n'
    + '  <link rel="stylesheet" href="' + css + '">\n'
    + '</head>\n<body>\n<main class="page">\n'
    + navigation
    + '  <div class="frame">\n    <article class="slide' + (cover ? ' cover' : '')
    + (slide.layout ? ' ' + slide.layout : '')
    + (!slide.showSection && !cover ? ' section-hidden' : '') + '" data-section="' + escapeHtml(slide.section) + '">\n'
    + '      <header class="slide-header">\n'
    + (cover || !slide.showSection ? '' : '        <p class="section">' + escapeHtml(slide.section) + '</p>\n')
    + title + '      </header>\n'
    + slideBody + '    </article>\n  </div>\n'
    + (details ? '  <details class="speaker">\n    <summary>Материалы докладчика'
      + speakerTime + '</summary>\n' + details + '  </details>\n' : '')
    + contents + '</main>\n</body>\n</html>\n';
}

const isSlideFile = (file) => /^\d{2}-[a-z0-9-]+\.md$/.test(file);
const entries = await readdir(sourceDirectory, { withFileTypes: true });
const files = entries.map((entry) => entry.name).filter(isSlideFile).sort();
if (files.length === 0) throw new Error('В presentation/source нет Markdown-слайдов');
const backupFiles = entries.some((entry) => entry.name === 'backup' && entry.isDirectory())
  ? (await readdir(backupDirectory)).filter(isSlideFile).sort().map((file) => 'backup/' + file)
  : [];
const allSlides = await Promise.all([...files, ...backupFiles].map(async (file, index) => {
  const source = await readFile(new URL(file, sourceDirectory), 'utf8');
  return parseSlide(file, source, index === 0);
}));
const slides = allSlides.slice(0, files.length);
const slideLinks = new Map(allSlides.map((slide) => [
  new URL(slide.file, sourceDirectory).href, new URL(slide.output, sourceDirectory),
]));
await Promise.all(allSlides.map((slide) => resolveLinks(slide, slideLinks)));

let elapsed = 0;
for (const slide of slides) {
  slide.start = elapsed;
  elapsed += slide.duration;
}
const pages = allSlides.map((slide, index) => renderPage(slide, index < slides.length ? index : -1, slides));
await Promise.all(allSlides.map((slide, index) => writeFile(new URL(slide.output, sourceDirectory), pages[index], 'utf8')));
console.log('HTML: ' + slides.length + ' слайдов, ' + clock(elapsed) + ' · ' + fileURLToPath(sourceDirectory));
