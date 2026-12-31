import {useEffect,useState} from 'react';
const KEY='signal-digest-theme-v1';
export function resolveTheme(storage,media){
  try{storage=storage??(typeof window!=='undefined'?window.localStorage:undefined);const saved=storage?.getItem(KEY);if(saved==='light'||saved==='dark')return saved}catch{}
  try{media=media??(typeof window!=='undefined'&&window.matchMedia?window.matchMedia('(prefers-color-scheme: dark)'):null)}catch{}
  return media?.matches?'dark':'light';
}
export function useTheme(){
  const [theme,setTheme]=useState(()=>resolveTheme());
  useEffect(()=>{document.documentElement.dataset.theme=theme;document.documentElement.style.colorScheme=theme;try{localStorage.setItem(KEY,theme)}catch{}},[theme]);
  return [theme,()=>setTheme(t=>t==='dark'?'light':'dark')];
}
