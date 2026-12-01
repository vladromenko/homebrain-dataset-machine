export function releaseControlEditor() {
 if(document.hidden||!document.hasFocus()||document.querySelector('[role="dialog"]'))return;
 const element=document.activeElement as HTMLElement|null;
 if(element&&(element.matches('input,textarea,select')||element.isContentEditable))element.blur();
}
