// Console command xs_dump: writes every piece auto equip can choose from to the log, one line
// each, so a real inventory can be turned into a test inventory (tests/planner/fixture.mjs reads
// these lines; the format is written up there). Every line starts "dump " and goes through XsLog.
// Spliced into the inventory list's main script by build.py (see tools/scripts/splice.py).
function XsDump()
{
   if(!g_ActiveState || g_Mode != InvEnum.MODE_PLAYER || g_XsJob != undefined || g_XsAll != undefined)
   {
      return undefined;
   }
   if(g_Data.CurrentFilter != InvEnum.FILTER_ALL)
   {
      g_Data.SetFilter(InvEnum.FILTER_ALL,_root.UpdateTabButtons);
   }
   clearInterval(g_XsDumpTimer);
   g_XsDumpTimer = setInterval(XsDumpNow,300);
}
function XsDumpItem(it)
{
   return "dump item id=" + it.Id + " kind=" + it.XKind + " slot=" + it.XSlot + " arch=" + it.XArch + " x=" + it.X0 + "," + it.X1 + "," + it.X2 + "," + it.X3 + "," + it.X4 + "," + it.X5 + "," + it.X6 + " q=" + it.Quality + " health=" + it.Health + " str=" + it.XStr + " agi=" + it.XAgi + " wclass=" + it.XWClass + " stat=" + it.MainStat + " worn=" + it.OutfitPresence + " name=" + it.Name;
}
function XsDumpNow()
{
   clearInterval(g_XsDumpTimer);
   var list = XsCandidates();
   var weapons = function(it)
   {
      if(!it.IsHeading && it.XKind == "W" && _root.g_Data.IsOwnerPlayer(it.InventoryId))
      {
         list.push(it);
      }
   };
   g_Data.Childrens.Call(weapons);
   XsLog("dump begin outfit " + g_CurrentOutfit + " str " + g_XsStrength + " agi " + g_XsAgility + " items " + list.length);
   var imp = InventoryItem.XsImp();
   var text = "";
   var s;
   for(s in imp)
   {
      text = text + (text == "" ? "" : ",") + s + ":" + imp[s];
   }
   XsLog("dump imp " + text);
   var parts = InventoryItem.XsParts();
   text = "";
   for(s in parts)
   {
      text = text + (text == "" ? "" : ",") + s + ":" + parts[s];
   }
   XsLog("dump part " + text);
   var done = {};
   var i = 0;
   var arch;
   while(i < list.length)
   {
      arch = list[i].XArch;
      if(arch != "" && !done["a" + arch])
      {
         done["a" + arch] = true;
         XsLog("dump arch " + arch + " " + InventoryItem.XsCover(arch).join(","));
      }
      i = i + 1;
   }
   i = 0;
   while(i < list.length)
   {
      XsLog(XsDumpItem(list[i]));
      i = i + 1;
   }
   XsLog("dump end items " + list.length);
   XsSay("Wrote " + list.length + " pieces to the log");
}
