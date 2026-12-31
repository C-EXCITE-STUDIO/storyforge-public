import assert from 'node:assert/strict'
import { assess, frame } from './assessment.js'

const make = (line,text) => ({ line,text,original:text,report:{arcs:[{name:'我'}],payoffs:[]} })
const chapters=[make('甲','指紋'),make('乙','雨衣'),make('甲','回答')]
const book={chapters}
chapters[2].candidates=[{seed:'雨衣',quote:'回答',label:'失物',planted:1}]
chapters[2].report.payoffs=[{label:'失物',verdict:'部分'}]
chapters[2].anchors=['回答']
const report=assess(book)
assert.equal(report.cards.length,2)
assert.equal(report.readings[0].from,1)
assert.equal(report.readings[0].intact,true)
assert.equal(report.queue[0].priority,3)
assert.equal(assess(book,[0,0,0]).queue.length,0)
assert.deepEqual(frame(book)[1].plant,[1])
assert(!JSON.stringify(frame(book)).includes('雨衣'))
chapters[0].original='雨衣'
assert.equal(assess(book).readings[0].from,null)
chapters[2].text='更改'
assert.deepEqual(assess(book).rows[2].lost,['回答'])
chapters[2].done=true
assert.equal(assess(book).queue.length,0)
chapters[0].text=chapters[1].text='一個故事從燈塔開始到城市邊緣才真正結束'
assert.equal(assess(book).repeats.length,1)

import { checkFrame } from './assessment.js'
assert.deepEqual(checkFrame(frame(book)),frame(book))
assert.throws(()=>checkFrame([{...frame(book)[0],cause:1}]))

import { batchRequest,duplicateTitles } from './assessment.js'
const v={plan:Array(7),brief:'1-6 選拔\n7-7 奪冠'}
assert(batchRequest(v,[]).brief.endsWith('1-6 選拔'))
assert(batchRequest(v,Array(6)).brief.endsWith('7-7 奪冠'))
assert.deepEqual(duplicateTitles([{title:'候補'},{title:'候補 '}]),['候補'])
