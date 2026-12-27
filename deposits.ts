import csv from './usgs.csv?raw'
export const deposits = csv.trim().split('\n').slice(1).map(line=>{
 const [id,name,y,x,grade]=line.split(',')
 return {id,name,y:+y,x:+x,grade:+grade}
})
export const source="https://pubs.usgs.gov/sir/2010/5090/j/sir2010-5090j_text.pdf#page=122"
