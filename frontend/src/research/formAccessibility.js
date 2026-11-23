import {useEffect} from 'react';

const fields=new Set(['district','area_sqm','rooms','floor','total_floors','presetId']);
export function fieldAccessibility(error,field,hintId,errorId){
 const invalid=error?.code==='validation'&&Array.isArray(error.fields)&&error.fields.includes(field);
 return {'aria-invalid':invalid||undefined,'aria-describedby':[hintId,invalid&&errorId].filter(Boolean).join(' ')||undefined};
}
export function focusFirstInvalid(error,resolve){
 if(error?.code!=='validation'||!Array.isArray(error.fields))return null;
 for(const field of error.fields){
  if(!fields.has(field))continue;
  const control=resolve(field);
  if(typeof control?.focus==='function'){control.focus();return field;}
 }
 return null;
}
export function useValidationFocus(error,prefix){
 useEffect(()=>{focusFirstInvalid(error,field=>document.getElementById(`${prefix}${field==='presetId'?'preset':field}`));},[error,prefix]);
}
