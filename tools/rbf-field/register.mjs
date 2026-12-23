import {readFileSync} from 'node:fs'
import {ontoBank} from './sources.mjs'
const bank=await ontoBank(async()=>readFileSync(process.argv[2],'utf8'))
console.log(JSON.stringify(bank))
