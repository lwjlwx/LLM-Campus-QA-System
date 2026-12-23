import fs from 'node:fs/promises';
import path from 'node:path';
import {spawn} from 'node:child_process';
import {createRequire} from 'node:module';
const require = createRequire('C:/Users/lwj20/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/package.json');
const {chromium} = require('playwright');
const root = 'D:/Desktop/project';
const work = path.join(root, 'report_work');
const shots = path.join(work, 'screenshots');
await fs.mkdir(shots, {recursive:true});
const base = 'http://127.0.0.1:8068';
const log = await fs.open(path.join(work, 'demo-server.log'), 'a');
const server = spawn('D:/anaconda3/python.exe', ['-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8068'], {cwd:root,windowsHide:true,env:{...process.env,DATA_DIR:path.join(work,'demo_data'),OLLAMA_HOST:'http://127.0.0.1:11435'},stdio:['ignore',log.fd,log.fd]});
let browser;
const figures=[];
const conversations=[];
const delay = ms => new Promise(resolve=>setTimeout(resolve,ms));
try {
  for(let i=0;i<60;i++) {try {const r=await fetch(base+'/'); if(r.ok) break;} catch {} if(i===59) throw Error('演示服务未启动'); await delay(250);}
  browser=await chromium.launch({executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});
  const context=await browser.newContext({viewport:{width:1180,height:900},deviceScaleFactor:2,acceptDownloads:true});
  const page=await context.newPage();
  await context.grantPermissions(['clipboard-read','clipboard-write'],{origin:base});
  await page.goto(base,{waitUntil:'networkidle'});
  async function capture(name,caption,full=true) {
    await page.locator('#toast').evaluate(el=>{if(!el.classList.contains('show')) el.style.pointerEvents='none';});
    const filename=name+'.png';
    await (full?page:page.locator('main')).screenshot({path:path.join(shots,filename),animations:'disabled'});
    figures.push({file:filename,caption,url:page.url(),width:1180,height:900});
    console.log('Screenshot:', name);
  }
  async function view(name) {await page.evaluate(n=>showView(n),name); await delay(450);}
  async function ask(question,{fresh=false,kb=true,streamShot=false}={}) {
    if(fresh) await page.locator('#new-chat').click();
    await view('chat');
    await page.locator('#kb-toggle').setChecked(kb);
    await page.locator('#input').fill(question);
    const begin=Date.now();
    await page.locator('#send').click();
    if(streamShot) {
      try {await page.waitForFunction(()=>isSending && document.querySelector('.msg.assistant:last-child .bubble')?.textContent.length>3,{},{timeout:10000}); await capture('07_streaming','流式问答生成过程',false);} catch {console.log('Streaming frame too brief to capture');}
    }
    await page.waitForFunction(()=>!isSending,{},{timeout:150000});
    const data=await page.evaluate(()=>({id:currentConversationId,answer:document.querySelector('.msg.assistant:last-child .bubble')?.textContent || '',error:document.querySelector('.msg.assistant:last-child .retry-btn')?.textContent || ''}));
    if(data.error || !data.id) throw Error('回答未完成：'+data.answer);
    conversations.push({question,...data,seconds:(Date.now()-begin)/1000});
    return data;
  }
  await capture('01_home','系统首页和聊天输入入口');
  await ask('你是谁？',{fresh:true,kb:false});
  await capture('02_identity','智能助教身份介绍',false);
  await view('knowledge');
  await page.locator('#knowledge-import-main').click();
  await page.waitForFunction(()=>document.querySelectorAll('#document-table-body tr').length>=2 && !document.querySelector('.table-empty'),{},{timeout:120000});
  await capture('03_sample_import','示例课程资料导入与知识库列表');
  const courseFile=path.join(work,'人工智能导论演示课程.txt');
  await fs.writeFile(courseFile,'《人工智能导论演示课程》\n本资料为实训功能演示，不代表学校实际教学安排。\n考核方式：平时成绩23%，实验成绩27%，期末考试50%。\n课程总学时48学时，其中理论32学时，实验16学时。\n教师答疑：每周三15:00至16:00，教学楼A203。\n学习重点：监督学习、过拟合、模型评估、训练集与测试集划分。','utf8');
  await page.locator('#file-input-main').setInputFiles(courseFile);
  await page.getByText('人工智能导论演示课程.txt',{exact:true}).first().waitFor({timeout:120000});
  await capture('04_upload','上传课程资料与切片结果');
  await ask('什么是二叉树的遍历方式？请用四个要点回答。',{fresh:true,kb:false});
  await capture('05_course_qa','大模型课程知识点答疑',false);
  const rag=await ask('人工智能导论演示课程的考核比例是什么？',{fresh:true,kb:true,streamShot:true});
  if(!rag.answer.includes('23%') || !rag.answer.includes('27%')) throw Error('课程资料比例回答不符');
  await capture('06_rag_answer','根据上传课程资料回答考核比例',false);
  await page.locator('.msg.assistant:last-child .source-detail').first().locator('summary').click();
  await capture('08_source','展开检索参考来源及原文摘要',false);
  await ask('那实验占多少？',{kb:true});
  await capture('09_followup','保持课程上下文的多轮追问',false);
  await ask('直角三角形两直角边为5和12，求斜边，展示勾股定理公式，简洁回答。',{fresh:true,kb:false});
  await page.locator('.msg.assistant .katex').first().waitFor();
  await capture('10_formula','数学公式与计算结果的可视化显示',false);
  await ask('给出Python递归实现二叉树中序遍历的函数，代码不超过10行，然后用一句话说明访问顺序。',{fresh:true,kb:false});
  await page.locator('.msg.assistant pre').first().waitFor();
  await capture('11_code','Markdown代码块与缩进显示',false);
  const plan=await ask('请给出数据结构期末复习的3天计划，每天两项任务，简洁回答。',{fresh:true,kb:false});
  await capture('12_learning_plan','学习辅助与复习计划建议',false);
  await page.locator('.msg.assistant:last-child [data-feedback="helpful"]').click();
  await page.locator('.msg.assistant:last-child [data-feedback="helpful"].selected').waitFor();
  await capture('13_feedback','提交有帮助的回答质量反馈',false);
  await page.locator('.msg.assistant:last-child .copy-answer').click();
  await page.waitForFunction(()=>document.querySelector('#toast').textContent.includes('回答已复制'));
  await capture('14_copy','复制回答成功提示',false);
  await page.locator('#new-chat').click();
  await page.evaluate(id=>openConversation(id),plan.id);
  await page.waitForFunction(()=>document.querySelector('#chat-sub').textContent.includes('历史对话'));
  await capture('15_history','历史对话查看与恢复');
  const downloadPromise=page.waitForEvent('download');
  await page.locator('#export-chat').click();
  const download=await downloadPromise;
  const exported=path.join(work,'export-'+download.suggestedFilename());
  await download.saveAs(exported);
  const exportText=await fs.readFile(exported,'utf8');
  if(!exportText.includes('助教') || !exportText.includes('学生')) throw Error('导出内容不完整');
  await capture('16_export','导出当前对话为Markdown文件',false);
  await view('knowledge');
  const row=page.locator('#document-table-body tr').filter({hasText:'人工智能导论演示课程.txt'});
  await row.locator('button').click();
  await page.waitForFunction(()=>!document.querySelector('#document-table-body')?.textContent.includes('人工智能导论演示课程.txt'));
  await capture('17_delete_document','删除资料后的知识库管理页面');
  await ask('你是谁？',{fresh:true,kb:false});
  const deleteId=await page.evaluate(()=>currentConversationId);
  await page.evaluate(id=>deleteConversation(id),deleteId);
  await page.waitForFunction(()=>!currentConversationId);
  await capture('18_delete_chat','删除会话后的页面与确认提示');
  await view('dashboard');
  await page.waitForFunction(()=>Number(document.querySelector('#stat-feedback').textContent)>=1);
  await capture('19_dashboard','项目概览与真实资料会话反馈统计');
  await page.locator('#model-settings-open').click();
  await page.locator('#model-settings-dialog').waitFor({state:'visible'});
  if(await page.locator('#setting-api-key').inputValue()) throw Error('设置页面不应回显密钥');
  await capture('20_model_settings','云端模型与API设置界面 密钥不回显');
  await page.locator('#model-settings-cancel').click();
  await view('knowledge');
  const emptyFile=path.join(work,'空白演示资料.txt');
  await fs.writeFile(emptyFile,'');
  await page.locator('#file-input-main').setInputFiles(emptyFile);
  await page.waitForFunction(()=>document.querySelector('#toast').textContent.includes('不能上传空文件'));
  await capture('21_upload_error','空文件上传被拒绝的错误提示');
  const health=await (await fetch(base+'/api/health')).json();
  await fs.writeFile(path.join(work,'screenshot_manifest.json'),JSON.stringify({figures,conversations,export_file:path.basename(exported),health:{provider:health.provider,model:health.llm_model,kb_chunks:health.kb_chunks,kb_documents:health.kb_documents.length}},null,2),'utf8');
  console.log('Capture complete:',figures.length,'actual UI screenshots');
} finally {
  if(browser) await browser.close();
  server.kill();
  await log.close();
}
