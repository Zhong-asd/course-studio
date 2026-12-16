// 只在本机请求预览。编辑后重新检查，发送时只使用最后一次预览返回的字段。
function reviewBeforeSending(task) {
  const dialog = $('review'), accept = $('review-accept'), status = $('review-status');
  const mode = task === 'lesson' ? 'lesson' : 'topics';
  const keys = mode === 'lesson' ? ['material', 'topic', 'question'] : ['material'];
  const labels = {material: '课程材料', topic: '知识点', question: '你的提问'};
  const kinds = {EMAIL: '邮箱', PHONE: '电话', NAME: '姓名', STUDENT_ID: '学号'};
  const local = task === 'local';
  const title = local ? '核对脱敏后的课程材料' : mode === 'topics' ? '整理主题前核对材料' : '生成讲解前核对内容';
  const actionLabel = local ? '确认并应用到材料框' : '确认并发送至 DeepSeek';
  const inputs = {};
  let review = null;

  $('review-title').textContent = title;
  $('review-fields').replaceChildren();
  $('review-summary').textContent = '';
  $('review-cancel').onclick = () => dialog.close();
  for (const key of keys) {
    const label = node('label', labels[key]);
    const input = document.createElement(key === 'topic' ? 'input' : 'textarea');
    input.id = label.htmlFor = 'review-' + key;
    if (key === 'topic') input.type = 'text';
    else input.rows = key === 'question' || !$(key).value ? 2 : 9;
    input.spellcheck = false;
    input.autocomplete = 'off';
    input.oninput = () => {
      review = null;
      $('review-summary').textContent = '已编辑，请重新检查后再确认。';
      accept.textContent = '重新检查';
      status.textContent = '';
    };
    inputs[key] = input;
    $('review-fields').append(label, input);
  }
  // 关闭时清除预览。旧请求即使晚到也不能写入新打开的对话框。
  const isCurrent = () => dialog.open && $('review-material') === inputs.material;
  dialog.onclose = () => {
    if (dialog.open) return;
    $('review-fields').replaceChildren();
    accept.onclick = null;
  };

  async function scan(initial) {
    accept.disabled = true;
    accept.textContent = '检查中…';
    status.classList.remove('error');
    status.textContent = '正在本机检查…';
    const fields = {};
    for (const key of keys) {
      inputs[key].readOnly = true;
      fields[key] = (initial ? $(key) : inputs[key]).value;
    }
    try {
      const result = await post('/api/learn/privacy', {mode, ...fields});
      if (!isCurrent()) return;
      review = result;
      for (const key of keys) inputs[key].value = review.fields[key];
      const counts = Object.entries(review.counts);
      const total = counts.reduce((sum, [, n]) => sum + n, 0);
      $('review-summary').textContent = total
        ? '本次替换 ' + total + ' 处 · ' + counts.map(([k, n]) => kinds[k] + ' ' + n).join(' / ')
        : '本次未匹配到新信息，仍需手动核对。';
      status.textContent = local ? '仅更新页面中的材料，不改原文件，不发送给 AI。'
                                 : '仅将上方内容发送至 DeepSeek。取消不会发送。';
      accept.textContent = actionLabel;
      accept.disabled = false;
    } catch (error) {
      if (!isCurrent()) return;
      status.textContent = error.message;
      status.classList.add('error');
      accept.textContent = '重新检查';
      if (initial) {
        $('review-fields').replaceChildren();
        accept.textContent = '请先修改输入';
      } else accept.disabled = false;
    } finally {
      for (const input of Object.values(inputs)) input.readOnly = false;
    }
  }

  accept.onclick = async () => {
    if (!review) return scan(false);
    const {fields, token} = review;
    if (keys.some(key => inputs[key].value !== fields[key])) return scan(false);
    accept.disabled = true;
    if ($('material').value !== fields.material) $('topics').replaceChildren();
    for (const key of keys) $(key).value = fields[key];
    dialog.close();
    if (local) {
      $('topics-status').classList.remove('error');
      $('topics-status').textContent = '已应用脱敏材料，仅在本机处理。';
      return;
    }
    await action(mode + '-button', mode + '-status', async () => {
      const result = await post('/api/learn/' + mode, {...fields, token, confirmed: true});
      if (mode === 'lesson') showLesson(result);
      else if ($('material').value === fields.material) showTopics(result);
    });
  };
  dialog.showModal();
  dialog.scrollTop = 0;
  scan(true);
}
