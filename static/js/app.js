(() => {
  const root = document.documentElement;
  const themeButton = document.querySelector('#theme-toggle');
  function applyTheme(theme) {
    root.dataset.theme = theme;
    document.querySelector('#theme-icon').textContent = theme === 'dark' ? '☀' : '☾';
    document.querySelector('#theme-label').textContent = theme === 'dark' ? 'Light mode' : 'Dark mode';
    themeButton.setAttribute('aria-label', theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme');
  }
  let theme = 'light';
  try { theme = localStorage.getItem('careerai-theme') || 'light'; } catch (_) {}
  applyTheme(theme === 'dark' ? 'dark' : 'light');
  themeButton.addEventListener('click', () => {
    theme = root.dataset.theme === 'dark' ? 'light' : 'dark';
    applyTheme(theme);
    try { localStorage.setItem('careerai-theme', theme); } catch (_) {}
  });
  const menu = document.querySelector('#menu-toggle');
  menu.addEventListener('click', () => {
    const opened = document.body.classList.toggle('nav-open');
    menu.setAttribute('aria-expanded', String(opened));
  });
  document.querySelectorAll('.navigation a').forEach(a => a.addEventListener('click', () => {
    document.body.classList.remove('nav-open'); menu.setAttribute('aria-expanded','false');
  }));
  document.querySelectorAll('.alert-close').forEach(button => button.addEventListener('click', () => button.closest('.alert').remove()));
  document.querySelectorAll('form[data-confirm]').forEach(form => form.addEventListener('submit', e => { if (!confirm(form.dataset.confirm)) e.preventDefault(); }));
  const resumeForm = document.querySelector('#resume-form');
  if (resumeForm) {
    const file = document.querySelector('#resume'), name = document.querySelector('#file-name'), zone = document.querySelector('#drop-zone'), text = document.querySelector('#resume-text');
    function setSource() {
      const source = resumeForm.querySelector('input[name=source]:checked').value;
      resumeForm.querySelectorAll('.source-panel').forEach(panel => {
        panel.hidden = panel.dataset.source !== source;
        panel.querySelectorAll('input,textarea').forEach(field => field.disabled = panel.hidden);
      });
      file.required = source === 'pdf'; text.required = source === 'text';
    }
    resumeForm.querySelectorAll('input[name=source]').forEach(input => input.addEventListener('change',setSource));
    setSource();
    function displayFile() {
      name.textContent = file.files.length ? file.files[0].name : 'Click to browse or drag and drop';
      file.setCustomValidity(file.files.length && file.files[0].size > 5*1024*1024 ? 'Choose a file under 5 MB.' : '');
    }
    file.addEventListener('change', displayFile);
    for (const event of ['dragenter','dragover']) zone.addEventListener(event, e => {e.preventDefault();zone.classList.add('dragging');});
    for (const event of ['dragleave','drop']) zone.addEventListener(event, e => {e.preventDefault();zone.classList.remove('dragging');});
    zone.addEventListener('drop', e => { if (e.dataTransfer.files.length) { try { file.files = e.dataTransfer.files; displayFile(); } catch (_) {} } });
    window.addEventListener('pageshow', () => { const button=document.querySelector('#analyze-submit'); button.disabled=false; button.textContent='Analyze resume →'; });
    resumeForm.addEventListener('submit', () => { const button=document.querySelector('#analyze-submit'); button.textContent='Analyzing…'; button.disabled=true; });
  }
  const interviewForm = document.querySelector('#interview-form');
  if (interviewForm) {
    const fields = Array.from(interviewForm.querySelectorAll('textarea'));
    const counter = document.querySelector('#answer-count');
    const update = () => {counter.textContent = fields.filter(f=>f.value.trim()).length+' / '+fields.length+' answered';};
    fields.forEach(f=>f.addEventListener('input',update)); update();
  }
})();
