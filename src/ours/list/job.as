// Auto equip, the job: puts the planned outfit on one double-click at a time, checks the result
// against the game's own totals, puts the old outfit back if it is worse, and writes the log.
// Also the entry points the Lua script calls (fc_xs...) and the "set all three outfits" run.
// Spliced into the inventory list's main script by build.py (see tools/scripts/splice.py).
function XsLog(text)
{
   flash.external.ExternalInterface.call("onXsEvent","log:" + text,0);
}
function XsLogItem(item)
{
   if(item == undefined)
   {
      return "-";
   }
   return item.Name + " [cha " + XsN(item.X0,"?") + " con " + XsN(item.X1,"?") + " vis " + XsN(item.X2,"?") + " noi " + XsN(item.X3,"?") + " def " + XsN(item.X4,"?") + "/" + XsN(item.X5,"?") + "/" + XsN(item.X6,"?") + " x" + InventoryItem.XsGuard(item.XArch) + " arch " + item.XArch + " q" + item.Quality + (XsN(item.XWash,0) > XsN(item.X0,0) ? " washed " + item.XWash : "") + "]";
}
function XsLogPlan(job, list, plan)
{
   var now = {};
   var i = 0;
   var s;
   while(i < list.length)
   {
      if(XsWorn(list[i]))
      {
         now[list[i].XSlot] = list[i];
      }
      i = i + 1;
   }
   XsLog("plan goal " + job.goal + " items " + list.length + " score now " + XsLook(now,job.goal) + " planned " + XsLook(plan,job.goal));
   var slots = {};
   for(s in now)
   {
      slots[s] = true;
   }
   for(s in plan)
   {
      slots[s] = true;
   }
   for(s in slots)
   {
      XsLog("slot " + s + (now[s] == plan[s] ? " keep " : " now ") + XsLogItem(now[s]) + (now[s] == plan[s] ? "" : " -> plan " + XsLogItem(plan[s])));
   }
}
function XsJobPlan(job, list)
{
   var want = {};
   var s;
   var w;
   var i = 0;
   var usable = [];
   while(i < list.length)
   {
      if(job.banned == undefined || !job.banned[list[i].Id])
      {
         usable.push(list[i]);
      }
      i = i + 1;
   }
   if(job.planIds == undefined)
   {
      w = XsPlanLook(usable,job.goal);
      XsLogPlan(job,list,w);
      job.planIds = {};
      for(s in w)
      {
         if(w[s] != undefined)
         {
            job.planIds[s] = w[s].Id;
         }
      }
   }
   i = 0;
   while(i < list.length)
   {
      s = list[i].XSlot;
      if(job.planIds[s] != undefined && job.planIds[s] == list[i].Id)
      {
         want[s] = list[i];
      }
      i = i + 1;
   }
   return want;
}
function XsTried(job, id)
{
   var _loc1_ = job.tried[id];
   return _loc1_ != undefined ? _loc1_ : 0;
}
function XsNextAction(job)
{
   var _loc7_ = XsCandidates();
   var _loc6_ = XsJobPlan(job,_loc7_);
   var _loc8_ = {};
   var _loc5_;
   for(_loc5_ in _loc6_)
   {
      if(_loc6_[_loc5_] != undefined)
      {
         _loc8_[XsGroup(Number(_loc5_))] = true;
      }
   }
   var _loc4_ = [43,42,39,38,37,34,33,7,23,22,8,19,18,30,32,31,36,35,41,40];
   var _loc3_ = 0;
   var _loc2_;
   var _loc1_;
   while(_loc3_ < _loc4_.length)
   {
      _loc2_ = 0;
      while(_loc2_ < _loc7_.length)
      {
         _loc1_ = _loc7_[_loc2_];
         if(_loc1_.XSlot == _loc4_[_loc3_] && XsWorn(_loc1_) && _loc6_[_loc1_.XSlot] != _loc1_ && !_loc8_[XsGroup(_loc1_.XSlot)] && XsTried(job,_loc1_.Id) < 2)
         {
            return _loc1_;
         }
         _loc2_ = _loc2_ + 1;
      }
      _loc3_ = _loc3_ + 1;
   }
   _loc4_ = [40,41,35,36,31,32,30,37,38,39,42,33,34,43,7,8,22,23,19,18];
   _loc3_ = 0;
   while(_loc3_ < _loc4_.length)
   {
      _loc1_ = _loc6_[_loc4_[_loc3_]];
      if(_loc1_ != undefined && !XsWorn(_loc1_) && XsTried(job,_loc1_.Id) < 2)
      {
         return _loc1_;
      }
      _loc3_ = _loc3_ + 1;
   }
   var _loc9_;
   if(!job.noWeapons && (job.goal == 0 || job.goal == 3))
   {
      _loc9_ = XsWeaponPlan();
      if(_loc9_.dropShield != undefined && XsTried(job,_loc9_.dropShield.Id) < 2)
      {
         return _loc9_.dropShield;
      }
      if(_loc9_.main != undefined && !XsWorn(_loc9_.main) && !job.asked[_loc9_.main.Id])
      {
         job.asked[_loc9_.main.Id] = true;
         return _loc9_.main;
      }
      if(_loc9_.shield != undefined && !XsWorn(_loc9_.shield) && !job.asked[_loc9_.shield.Id])
      {
         job.asked[_loc9_.shield.Id] = true;
         return _loc9_.shield;
      }
   }
   return undefined;
}
function XsWornIds()
{
   var list = XsCandidates();
   var map = {};
   var i = 0;
   while(i < list.length)
   {
      if(XsWorn(list[i]))
      {
         map[list[i].Id] = list[i];
      }
      i = i + 1;
   }
   return map;
}
function XsEndJob(job, text)
{
   clearInterval(g_XsTimer);
   g_XsJob = undefined;
   XsSay(g_XsActNames[job.goal] + ": " + text);
   XsLog("done goal " + job.goal + ": " + text + " [changed " + job.done + ", refused " + job.failed + ", steps " + job.steps + "]");
}
// What washing the clothes would do for charisma, for the status line. Undefined when that is
// less than a point, or when the game's own number is not known. The game's number holds more
// than clothes, so only the difference comes from the mod's own sum. An estimate: the pieces'
// numbers are rounded before they are added up.
function XsWashNote(job)
{
   // with pieces changed, the number from before is another outfit's
   var r = job.done > 0 ? job.after : job.before;
   if(job.goal != 1 || r == undefined || r.cha >= 29.995)
   {
      return undefined;
   }
   var worn = XsWornIds();
   var clean = r.cha + XsLook(worn,1,true) - XsLook(worn,1);
   if(clean > 30)
   {
      clean = 30;
   }
   var now = Math.floor(r.cha + 0.5);
   var then = Math.floor(clean + 0.5);
   XsLog("charisma " + r.cha + " now, about " + clean + " with these clothes washed");
   if(clean - r.cha < 1 || then <= now)
   {
      return undefined;
   }
   return "Outfit " + (job.outfit + 1) + ": charisma " + now + ", " + then + " if washed";
}
function XsMissing(job)
{
   // How many slots do not hold what they held at the start: a piece not back, or one left on.
   var list = XsCandidates();
   var now = {};
   var i = 0;
   var n = 0;
   var s;
   while(i < list.length)
   {
      if(XsWorn(list[i]))
      {
         now[list[i].XSlot] = list[i].Id;
      }
      i = i + 1;
   }
   for(s in job.startIds)
   {
      if(now[s] != job.startIds[s])
      {
         n = n + 1;
      }
   }
   for(s in now)
   {
      if(job.startIds[s] == undefined)
      {
         n = n + 1;
      }
   }
   return n;
}
function XsPushed(job, item)
{
   if(job.restoring || job.wornBefore == undefined)
   {
      return undefined;
   }
   var worn = XsWornIds();
   var want = XsJobPlan(job,XsCandidates());
   var id;
   var v;
   var ban;
   if(job.pushes == undefined)
   {
      job.pushes = {};
   }
   // Returns true when it left a piece out, so the caller does not count this put-on as well.
   for(id in job.wornBefore)
   {
      v = job.wornBefore[id];
      if(worn[id] == undefined && v.Id != item.Id && want[v.XSlot] != undefined && want[v.XSlot].Id == v.Id)
      {
         if(!job.pushes[v.Id + ">" + item.Id])
         {
            job.pushes[item.Id + ">" + v.Id] = true;
            XsLog("putting on " + item.Name + " took off " + v.Name + "; it will be put on again");
         }
         else
         {
            ban = XsScore(v,job.goal) > XsScore(item,job.goal) ? item : v;
            job.banned[ban.Id] = true;
            job.planIds = undefined;
            XsLog(item.Name + " and " + v.Name + " take each other off; leaving out " + ban.Name + " and planning again");
            return true;
         }
      }
   }
}
function XsPutOn(job, item)
{
   if(job.restoring || job.banned[item.Id])
   {
      return undefined;
   }
   job.ons[item.Id] = (job.ons[item.Id] != undefined ? job.ons[item.Id] : 0) + 1;
   if(job.ons[item.Id] >= 3)
   {
      job.banned[item.Id] = true;
      job.planIds = undefined;
      XsLog(item.Name + " was put on three times and keeps coming off; leaving it out and planning again");
   }
}
function XsEquipStep()
{
   var job = g_XsJob;
   if(job == undefined)
   {
      clearInterval(g_XsTimer);
      return undefined;
   }
   if(job.outfit != g_CurrentOutfit)
   {
      XsEndJob(job,"stopped, outfit was switched");
      return undefined;
   }
   var item;
   if(job.pendingId != undefined)
   {
      item = g_Data.GetByKey(job.pendingId);
      // Look at the row again before clicking: a slow click from the try before may have landed
      // since the row was picked, and a second click would undo it.
      if(job.phase == 1 && (item == undefined || XsWorn(item) == job.pendingWorn))
      {
         job.phase = 2;
         job.pendingAt = getTimer();
         flash.external.ExternalInterface.call("onDoubleClicked",job.pendingId,g_XsClientId);
         return undefined;
      }
      if(item != undefined && XsWorn(item) == job.pendingWorn && getTimer() - job.pendingAt < 1500)
      {
         return undefined;
      }
      if(item != undefined && XsWorn(item) != job.pendingWorn)
      {
         job.done += 1;
         if(!job.pendingWorn)
         {
            if(!XsPushed(job,item))
            {
               XsPutOn(job,item);
            }
         }
      }
      else if(item != undefined)
      {
         job.tried[item.Id] = XsTried(job,item.Id) + 1;
         if(job.tried[item.Id] >= 2)
         {
            job.failed += 1;
            XsLog("refused " + (!job.pendingWorn ? "on " : "off ") + XsLogItem(item) + " slot " + item.XSlot);
            XsRefused(job,item);
         }
      }
      job.pendingId = undefined;
   }
   if(!g_ActiveState)
   {
      if(job.idleAt == undefined)
      {
         job.idleAt = getTimer();
      }
      if(job.restoring || getTimer() - job.idleAt < 20000)
      {
         return undefined;
      }
   }
   else
   {
      job.idleAt = undefined;
   }
   if((job.goal == 1 || job.goal == 2) && !job.begun)
   {
      if(getTimer() - job.createdAt < 300)
      {
         return undefined;
      }
      if(job.askedBefore == undefined)
      {
         job.askedBefore = getTimer();
         flash.external.ExternalInterface.call("onXsEvent","stats:before goal " + job.goal,0);
         return undefined;
      }
      if(job.before == undefined && getTimer() - job.askedBefore < 800)
      {
         return undefined;
      }
      job.begun = true;
      XsNoteStart(job);
      if(job.goal == 1 && job.before != undefined && job.before.cha >= 29.995)
      {
         XsEndJob(job,"already 30 (maximum)");
         return undefined;
      }
   }
   job.steps += 1;
   var next = g_ActiveState && g_Mode == InvEnum.MODE_PLAYER ? XsNextAction(job) : undefined;
   var missing;
   var note;
   // The limit is on work left over, not on ticks: waiting for the game's totals counts steps too.
   if(next != undefined && job.steps > 60)
   {
      next = undefined;
      if(!job.limit)
      {
         job.limit = true;
         XsLog("stopped at the limit of 60 steps");
      }
   }
   if(next == undefined)
   {
      if(XsVerify(job))
      {
         return undefined;
      }
      if(job.restoring)
      {
         missing = XsMissing(job);
         XsEndJob(job,missing <= 0 ? "kept yours, none better" : "old outfit not fully back, " + missing + (missing == 1 ? " piece differs" : " pieces differ"));
      }
      else
      {
         XsEndJob(job,job.done + " changed" + (job.failed <= 0 ? "" : ", " + job.failed + " refused") + (!job.limit ? "" : ", stopped at the step limit"));
         // A run that went well says what washing would do in place of the count, which the log
         // has: the line has no room for both.
         note = job.failed <= 0 && !job.limit ? XsWashNote(job) : undefined;
         if(note != undefined)
         {
            XsSay(note);
            if(g_XsAll != undefined)
            {
               g_XsAll.note = note;
            }
         }
      }
      return undefined;
   }
   job.endAt = undefined;
   job.askedAfter = undefined;
   job.after = undefined;
   job.pendingId = next.Id;
   job.pendingWorn = XsWorn(next);
   job.wornBefore = job.pendingWorn || job.restoring ? undefined : XsWornIds();
   job.pendingAt = getTimer();
   job.phase = 1;
   var focus = g_Data.FocusByKey(next.Id);
   XsSay(g_XsActNames[job.goal] + ": " + (!job.pendingWorn ? "on " : "off ") + next.Name + " [focus " + focus + ", try " + (XsTried(job,next.Id) + 1) + "]");
}
function XsEquipGoal(goal, noWeapons)
{
   if(!g_ActiveState || g_Mode != InvEnum.MODE_PLAYER || g_XsJob != undefined)
   {
      return undefined;
   }
   g_XsJob = {goal:goal,steps:0,tried:{},asked:{},ons:{},done:0,failed:0,phase:0,noWeapons:noWeapons == true,banned:{},startIds:{},createdAt:getTimer(),outfit:g_CurrentOutfit};
   XsLog("start goal " + goal + " outfit " + g_CurrentOutfit);
   // auto equip focuses rows, so the rows have to be in the list
   XsStolenShow(false);
   if(g_Data.CurrentFilter != InvEnum.FILTER_ALL && g_Data.CurrentFilter != InvEnum.FILTER_ARMOUR)
   {
      g_Data.SetFilter(InvEnum.FILTER_ALL,_root.UpdateTabButtons);
   }
   XsSay(g_XsActNames[goal] + "...");
   clearInterval(g_XsTimer);
   g_XsTimer = setInterval(XsEquipStep,120);
   Audio.Play(Audio.APSE_SORT);
}
function XsNoteStart(job)
{
   var list = XsCandidates();
   var i = 0;
   job.startIds = {};
   while(i < list.length)
   {
      if(XsWorn(list[i]))
      {
         job.startIds[list[i].XSlot] = list[i].Id;
      }
      i = i + 1;
   }
}
function XsRefused(job, item)
{
   if(job.restoring || job.pendingWorn)
   {
      return undefined;
   }
   job.banned[item.Id] = true;
   job.planIds = undefined;
   XsLog("the game refused " + item.Name + " twice; leaving it out and planning again");
}
function XsRealScore(goal, r)
{
   if(goal == 1)
   {
      return r.cha;
   }
   return 0 - ((r.con + 1) * 50 + (r.vib + 1) * 50 + r.noi * 100);
}
function XsVerify(job)
{
   if((job.goal != 1 && job.goal != 2) || job.restoring || job.before == undefined || job.done <= 0)
   {
      return false;
   }
   if(job.endAt == undefined)
   {
      job.endAt = getTimer();
      return true;
   }
   if(getTimer() - job.endAt < 300)
   {
      return true;
   }
   if(job.askedAfter == undefined)
   {
      job.after = undefined;
      job.askedAfter = getTimer();
      flash.external.ExternalInterface.call("onXsEvent","stats:after goal " + job.goal,0);
      return true;
   }
   if(job.after == undefined)
   {
      return getTimer() - job.askedAfter < 800;
   }
   var was = XsRealScore(job.goal,job.before);
   var now = XsRealScore(job.goal,job.after);
   XsLog("check goal " + job.goal + ": the game says before " + was + " after " + now);
   if(now < was - 0.004 || job.forceWorse)
   {
      job.restoring = true;
      job.planIds = job.startIds;
      job.tried = {};
      job.steps = 0;
      job.idleAt = undefined;
      XsLog("worse than before: putting the old outfit back");
      return true;
   }
   return false;
}
function fc_xsSetStats(tag, cha, con, vib, noi)
{
   var r = {cha:Number(cha) / 100,con:Number(con) / 10000,vib:Number(vib) / 10000,noi:Number(noi) / 10000};
   var job = g_XsJob;
   if(job == undefined)
   {
      return undefined;
   }
   if(Number(tag) == 2)
   {
      if(job.askedAfter != undefined)
      {
         job.after = r;
      }
   }
   else if(job.askedBefore != undefined && !job.begun)
   {
      job.before = r;
   }
}
function fc_xsSetPlayer(strength, agility)
{
   g_XsStrength = Number(strength);
   g_XsAgility = Number(agility);
}
function fc_xsSetOptions(columns, buttons)
{
   XsApplyOptions(Number(columns),Number(buttons));
}
function fc_xsPanel()
{
   // F11: the Columns panel, open or shut. Only the inventory has one; a trader's two lists
   // get this call too and do nothing.
   if(g_ActiveState && g_Mode == InvEnum.MODE_PLAYER)
   {
      XsPanelToggle();
   }
}
function fc_xsEquip(goal)
{
   if(Number(goal) == 9)
   {
      XsAllStart();
      return undefined;
   }
   if(Number(goal) == 200)
   {
      XsDump();
      return undefined;
   }
   if(Number(goal) >= 100)
   {
      if(g_XsJob == undefined)
      {
         XsEquipGoal(Number(goal) - 100,false);
         if(g_XsJob != undefined)
         {
            g_XsJob.forceWorse = true;
         }
      }
      return undefined;
   }
   XsEquipGoal(Number(goal),false);
}
function XsScreenName()
{
   // What the list is showing, for the log: the game uses this one list on several screens.
   if(g_Mode == InvEnum.MODE_PLAYER)
   {
      return "inventory";
   }
   if(g_Mode == InvEnum.MODE_SHOP_PLAYER || g_Mode == InvEnum.MODE_SHOP_TRADER)
   {
      return "trader";
   }
   return "list" + g_Mode;
}
function XsAskPlayer()
{
   // The list became active. The script answers with the player's strength and agility, and
   // notes in the log which screen is up.
   g_XsScreen = XsScreenName();
   flash.external.ExternalInterface.call("onXsEvent","player:" + g_XsScreen,0);
}
function XsAskOptions()
{
   // The game is filling this list, as it does on every screen that shows it (a trader screen
   // fills two). The script answers this list with the player's settings: XsSetOptions.
   flash.external.ExternalInterface.call("onXsEvent","options",0);
}
function XsNoteIdle()
{
   // The list stopped being active (closed, or the cursor went to another panel). Named as it
   // was when it became active, so the log's "open" and "closed" lines pair up.
   XsPanelShow(false);
   if(g_XsScreen != undefined)
   {
      flash.external.ExternalInterface.call("onXsEvent","idle:" + g_XsScreen,0);
   }
}
function XsAllStep()
{
   var _loc1_ = g_XsAll;
   if(_loc1_ == undefined)
   {
      clearInterval(g_XsAllTimer);
      return undefined;
   }
   if(g_XsJob != undefined)
   {
      return undefined;
   }
   if(!g_ActiveState || g_Mode != InvEnum.MODE_PLAYER)
   {
      clearInterval(g_XsAllTimer);
      g_XsAll = undefined;
      XsLog("all three: stopped, the inventory is not active");
      return undefined;
   }
   var _loc2_ = _loc1_.index >= 3 ? _loc1_.home : _loc1_.index;
   if(g_CurrentOutfit != _loc2_)
   {
      if(getTimer() - _loc1_.askedAt > 1200)
      {
         if(_loc1_.asks >= 8)
         {
            clearInterval(g_XsAllTimer);
            g_XsAll = undefined;
            XsSay("Could not switch outfits");
            XsLog("all three: stopped, could not switch outfits");
            return undefined;
         }
         _loc1_.asks += 1;
         _loc1_.askedAt = getTimer();
         flash.external.ExternalInterface.call("onXsEvent","outfitnext",0);
      }
      return undefined;
   }
   _loc1_.asks = 0;
   _loc1_.askedAt = 0;
   if(_loc1_.index >= 3)
   {
      clearInterval(g_XsAllTimer);
      g_XsAll = undefined;
      XsSay(_loc1_.note != undefined ? _loc1_.note : "All three outfits set");
      XsLog("all three: done, back on outfit " + g_CurrentOutfit);
      return undefined;
   }
   if(_loc1_.started != _loc1_.index)
   {
      _loc1_.started = _loc1_.index;
      XsEquipGoal(g_XsOutfitGoals[_loc1_.index],true);
      return undefined;
   }
   _loc1_.index += 1;
}
function XsAllStart()
{
   if(!g_ActiveState || g_Mode != InvEnum.MODE_PLAYER || g_XsJob != undefined || g_XsAll != undefined)
   {
      return undefined;
   }
   g_XsAll = {home:g_CurrentOutfit,index:0,started:-1,asks:0,askedAt:0};
   XsLog("all three: start, home outfit " + g_CurrentOutfit);
   clearInterval(g_XsAllTimer);
   g_XsAllTimer = setInterval(XsAllStep,200);
   Audio.Play(Audio.APSE_SORT);
}
