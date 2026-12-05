import fs from 'node:fs/promises'
import path from 'node:path'
import { pathToFileURL } from 'node:url'

const [runtime, skill, assets, build, destination, summaryPath] = process.argv.slice(2).map(p => path.resolve(p))
const { Presentation, PresentationFile } = await import(pathToFileURL(
  path.join(runtime,'node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs')).href)
const { makeSpeakerNotesParagraphs, finalizePresentation } = await import(pathToFileURL(
  path.join(skill,'container_tools/artifact_tool_utils.mjs')).href)
const report = JSON.parse(await fs.readFile(summaryPath,'utf8'))
await fs.mkdir(build,{recursive:true})
const deck = Presentation.create({slideSize:{width:960,height:720}})
const navy='#11123F', ink='#293347', pale='#EEF3FA'
function text(s,name,value,left,top,width,height,size,bold=false,color=ink) {
  const box=s.shapes.add({name,geometry:'textbox',position:{left,top,width,height},
    fill:'none',line:{fill:'none',width:0}})
  box.text=value;box.text.style={typeface:'Arial',fontSize:size+'pt',color,bold,verticalAlignment:'middle',
    insets:{left:0,right:0,top:0,bottom:0}}
}
function rect(s,name,left,top,width,height,fill) {
  s.shapes.add({name,geometry:'rect',position:{left,top,width,height},fill,line:{fill:'none',width:0}})
}
const mark=await fs.readFile(path.join(assets,'bits-header-mark.png'))
async function untitled(title,subtitle,index) {
  const s=deck.slides.add()
  s.background.fill='#FFFFFF'
  s.images.add({blob:mark.buffer.slice(mark.byteOffset,mark.byteOffset+mark.byteLength),
    contentType:'image/png',alt:'BITS Pilani Dubai Campus mark',position:{left:728,top:32,width:178,height:58}})
  text(s,'Title',title,50,35,660,60,25,true,navy)
  text(s,'Subtitle',subtitle,50,117,860,63,16)
  const colors=['#F6A922','#6DBFDB','#EF3023']
  for (const y of [102,673]) for (const [i,color] of colors.entries()) rect(s,'Campus rule',50+i*286,y,286,2,color)
  text(s,'Footer','AdaptiveGen V4  /  3 December 2026',50,684,650,18,10)
  text(s,'Page',String(index),878,684,25,18,10)
  return s
}
function note(s,cue) {
  s.speakerNotes.text=makeSpeakerNotesParagraphs({cues:[cue],
    sources:['V4 pilot-summary.json, quality-audit.json and archived provider traces.']})
}
function row(s,i,heading,copy) {
  const y=193+i*133
  rect(s,'Evidence panel',50,y,856,110,pale)
  text(s,'Evidence heading',heading,70,y+11,820,30,17,true,navy)
  text(s,'Evidence detail',copy,70,y+49,817,46,16)
}
let s=await untitled('Gemini annotation pilot','Seventeen screened development answers, two separate Flash-Lite prompts',1)
row(s,0,`${report.gemini.accepted} of 34 responses passed validation`,'One primary response combined an ambiguity flag with a missing review recommendation.')
row(s,1,`${report.gemini.pairs} comparable annotation pairs`,'All paired scores, concept judgments and misconception IDs agreed. Eight pairs differed on quotes or factual errors.')
row(s,2,'Human accuracy remains an open measurement','The assessor and verifier used the same model. Independent blind calibration is still pending.')
note(s,'Use as a research backup slide. Explain that pass-through validation measures structure and quote attribution. Both runs used the same model after 3.8 returned HTTP 503.')
s=await untitled('The model comparisons are exploratory','One live OpenAI request and six offline Gemma development cases',2)
row(s,0,'Local Gemma 4 26B','Six validated responses, with one score difference from Flash-Lite across the six matched cases.')
row(s,1,'GPT-5 nano','The one response matched the 0.00 score. It omitted the misconception ID that Gemini and Gemma reported.')
row(s,2,'Training readiness','External suggestions are evaluation only. The strict question-isolation rule leaves zero eligible training questions.')
note(s,'The GPT-5 nano request was explicitly authorized. Its estimated standard cost was US$0.000395. No new adapter was trained.')
const candidate=path.join(build,'v4-candidate.pptx')
await (await PresentationFile.exportPptx(deck)).save(candidate)
await finalizePresentation({workspaceDir:path.resolve(build,'../..'),candidatePath:candidate,finalPath:destination,
  pythonExecutable:path.join(runtime,'python/python.exe'),
  integrityValidatorPath:path.join(skill,'container_tools/inspect_presentation_package_integrity.py'),
  layoutValidatorPath:path.join(skill,'container_tools/inspect_presentation_layout_geometry.py'),
  layoutArgs:['--expected-slide-size-emu','9144000,6858000'], explicitTotalSlideCount:2,
  fontPolicy:{basis:'design',families:['Arial']},receiptPath:path.join(build,'validation.json'),
  verifyArtifactToolImport:true})
