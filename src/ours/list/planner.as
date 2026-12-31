// Auto equip, the planner: which pieces make the best outfit for a goal.
// Goals: 0 protection, 1 charisma, 2 stealth, 3 balanced. Reads the list's rows, changes nothing.
// Spliced into the inventory list's main script by build.py (see tools/scripts/splice.py).
// One piece on its own, scored as an outfit of that piece alone. Used where two pieces have to
// be weighed against each other (XsPushed in job.as).
function XsScore(item, goal)
{
   var one = {};
   one[item.XSlot] = item;
   return XsLook(one,goal);
}
function XsWorn(item)
{
   return (item.OutfitPresence & 1 << g_CurrentOutfit) != 0;
}
function XsGroup(slot)
{
   if(slot == 31 || slot == 32)
   {
      return 1;
   }
   if(slot == 33 || slot == 34)
   {
      return 2;
   }
   if(slot == 35 || slot == 36)
   {
      return 3;
   }
   if(slot == 40 || slot == 41)
   {
      return 4;
   }
   return 100 + slot;
}
function XsCandidates()
{
   var list = [];
   var _loc2_ = function(it)
   {
      if(it.IsHeading || it.XKind != "A" || !(it.XSlot > 0) || it.IsHorseEquip)
      {
         return undefined;
      }
      if(!_root.g_Data.IsOwnerPlayer(it.InventoryId))
      {
         return undefined;
      }
      var _loc2_ = it.XSlot;
      if(_loc2_ == 13 || _loc2_ == 14 || _loc2_ == 16 || _loc2_ == 21 || _loc2_ == 46 || _loc2_ == 44 || _loc2_ == 45)
      {
         return undefined;
      }
      list.push(it);
   };
   g_Data.Childrens.Call(_loc2_);
   return list;
}
var g_XsClash = {s31:[32],s32:[31,33],s33:[32,34],s34:[33],s35:[36],s36:[35],s40:[41],s41:[40]};
var g_XsNeeds = {s34:32,s37:36,s38:36,s39:36,s42:41,s43:30};
function XsN(v, missing)
{
   if(v == undefined || v <= -99990)
   {
      return missing;
   }
   return v;
}
// A whole outfit, scored for a goal the way the game adds it up (docs/NOTES.md, "How the game
// adds up an outfit" and "How the game adds up defence"). Higher is better for every goal.
// With washed, every piece counts with the charisma it has once the dirt and blood are off.
function XsLook(want, goal, washed)
{
   var imp = InventoryItem.XsImp();
   var topOrder = {};
   var topItem = {};
   var noise = 0;
   var defence = 0;
   var worn = 0;
   var slot;
   var item;
   var cov;
   var i;
   var s;
   var weight;
   for(slot in want)
   {
      item = want[slot];
      if(item != undefined)
      {
         cov = InventoryItem.XsCover(item.XArch);
         weight = 0;
         i = 0;
         while(i < cov.length)
         {
            s = cov[i];
            weight += imp[s];
            if(topOrder[s] == undefined || cov[i + 1] > topOrder[s])
            {
               topOrder[s] = cov[i + 1];
               topItem[s] = item;
            }
            i = i + 2;
         }
         noise += XsN(item.X3,0) * weight;
         // every layer counts, hidden or not, as much as the piece covers of each body part
         defence += (XsN(item.X4,0) + XsN(item.X5,0) + XsN(item.X6,0)) * InventoryItem.XsGuard(item.XArch);
         if(XsWorn(item))
         {
            worn += 1;
         }
      }
   }
   var charisma = 0;
   var seen = 0;
   for(s in imp)
   {
      item = topItem[s];
      if(item == undefined)
      {
         seen += imp[s] * 140;
      }
      else
      {
         charisma += imp[s] * (washed ? XsN(item.XWash,XsN(item.X0,0)) : XsN(item.X0,0));
         seen += imp[s] * (XsN(item.X1,80) + XsN(item.X2,60));
      }
   }
   var total = InventoryItem.XS_IMP_TOTAL;
   if(goal == 0)
   {
      return defence + charisma / total * 0.001 + worn * 0.000001;
   }
   if(goal == 1)
   {
      return charisma / total + defence * 0.00001 + worn * 0.000001;
   }
   if(goal == 2)
   {
      return 400 - (seen + noise) / total + worn * 0.000001;
   }
   // Balanced: the old per-piece weights (a third of the defence, twice the charisma, half the
   // noise of every piece), carried over to whole-outfit numbers. The game stops charisma at 30.
   charisma = charisma / total;
   if(charisma > 30)
   {
      charisma = 30;
   }
   return defence / 3 + charisma * 24 - noise / total * 2 + worn * 0.000001;
}
function XsCopy(want)
{
   var w = {};
   var k;
   for(k in want)
   {
      if(want[k] != undefined)
      {
         w[k] = want[k];
      }
   }
   return w;
}
function XsFeet(item)
{
   if(item == undefined || item.XSlot == 30 || item.XSlot == 43)
   {
      return false;
   }
   var c = InventoryItem.XsCover(item.XArch);
   var i = 0;
   while(i < c.length)
   {
      if(c[i] == 53 || c[i] == 59)
      {
         return true;
      }
      i = i + 2;
   }
   return false;
}
function XsFeetIn(w)
{
   var s;
   for(s in w)
   {
      if(XsFeet(w[s]))
      {
         return true;
      }
   }
   return false;
}
function XsClear(w, slot)
{
   var clash = g_XsClash["s" + slot];
   var i = 0;
   if(clash != undefined)
   {
      while(i < clash.length)
      {
         delete w[clash[i]];
         i = i + 1;
      }
   }
}
function XsTidy(w)
{
   if(w[32] == undefined)
   {
      delete w[34];
   }
   if(w[36] == undefined)
   {
      delete w[37];
      delete w[38];
      delete w[39];
   }
   if(w[41] == undefined)
   {
      delete w[42];
   }
   if(w[30] == undefined && !XsFeetIn(w))
   {
      delete w[43];
   }
}
function XsTry(want, slot, item, cand, goal)
{
   var w = XsCopy(want);
   if(item == undefined)
   {
      delete w[slot];
      XsTidy(w);
      return w;
   }
   XsClear(w,slot);
   var s;
   var gone = [];
   if(XsFeet(item))
   {
      delete w[30];
   }
   else if(slot == 30)
   {
      for(s in w)
      {
         if(XsFeet(w[s]))
         {
            gone.push(Number(s));
            delete w[s];
         }
      }
   }
   w[slot] = item;
   var need = g_XsNeeds["s" + slot];
   if(slot == 43 && XsFeetIn(w))
   {
      need = undefined;
   }
   var list;
   var i;
   var best;
   var bestScore;
   var score;
   if(need != undefined && w[need] == undefined)
   {
      list = cand[need];
      if(list == undefined || list.length == 0)
      {
         return undefined;
      }
      XsClear(w,need);
      bestScore = -1000000000;
      i = 0;
      while(i < list.length)
      {
         w[need] = list[i];
         score = XsLook(w,goal);
         if(score > bestScore)
         {
            bestScore = score;
            best = list[i];
         }
         i = i + 1;
      }
      w[need] = best;
   }
   // Footwear and a piece with feet are one choice, which one move has to make whole: footwear
   // that pushes out hose or leg plates with feet gets the best plain piece back in that slot,
   // and a plain piece in place of one with feet gets the best footwear with it.
   i = 0;
   while(i < gone.length)
   {
      XsFill(w,gone[i],cand,goal);
      i = i + 1;
   }
   if(slot != 30 && !XsFeet(item) && XsFeetIn(want) && !XsFeetIn(w) && w[30] == undefined)
   {
      XsFill(w,30,cand,goal);
   }
   XsTidy(w);
   return w;
}
// Puts the best plain piece (none with feet) for a slot into w, or leaves it empty if that
// scores better. A slot that needs another one that is empty stays empty.
function XsFill(w, slot, cand, goal)
{
   var list = cand[slot];
   var need = g_XsNeeds["s" + slot];
   if(list == undefined || (need != undefined && w[need] == undefined))
   {
      return undefined;
   }
   var best;
   var bestScore = XsLook(w,goal);
   var score;
   var i = 0;
   while(i < list.length)
   {
      if(!XsFeet(list[i]))
      {
         w[slot] = list[i];
         score = XsLook(w,goal);
         if(score > bestScore)
         {
            bestScore = score;
            best = list[i];
         }
      }
      i = i + 1;
   }
   delete w[slot];
   if(best != undefined)
   {
      w[slot] = best;
   }
}
function XsSlotList(list, goal)
{
   var all = {};
   var i = 0;
   var it;
   var s;
   var banned;
   var one;
   while(i < list.length)
   {
      it = list[i];
      s = it.XSlot;
      banned = goal == 2 && (s == 34 || s == 37 || s == 38 || s == 39 || s == 42 || s == 43);
      if(XsUsable(it) && !banned)
      {
         if(all[s] == undefined)
         {
            all[s] = [];
         }
         one = {};
         one[s] = it;
         all[s].push({it:it,v:XsLook(one,goal)});
      }
      i = i + 1;
   }
   var cand = {};
   var arr;
   var out;
   var k;
   var pick;
   for(s in all)
   {
      arr = all[s];
      out = [];
      while(out.length < 6 && arr.length > 0)
      {
         pick = 0;
         k = 1;
         while(k < arr.length)
         {
            if(arr[k].v > arr[pick].v)
            {
               pick = k;
            }
            k = k + 1;
         }
         out.push(arr[pick].it);
         arr.splice(pick,1);
      }
      cand[s] = out;
   }
   return cand;
}
function XsClimb(want, cand, goal)
{
   var slots = [35,36,40,41,30,31,32,33,34,37,38,39,42,43,23,22,7,8,18,19];
   var best = XsLook(want,goal);
   var improved = true;
   var rounds = 0;
   var none;
   var i;
   var j;
   var s;
   var list;
   var w;
   var v;
   while(improved && rounds < 6)
   {
      improved = false;
      rounds = rounds + 1;
      i = 0;
      while(i < slots.length)
      {
         s = slots[i];
         list = cand[s];
         if(list != undefined)
         {
            j = 0;
            while(j < list.length)
            {
               if(want[s] != list[j])
               {
                  w = XsTry(want,s,list[j],cand,goal);
                  if(w != undefined)
                  {
                     v = XsLook(w,goal);
                     if(v > best + 0.00005)
                     {
                        best = v;
                        want = w;
                        improved = true;
                     }
                  }
               }
               j = j + 1;
            }
         }
         if(want[s] != undefined)
         {
            w = XsTry(want,s,none,cand,goal);
            v = XsLook(w,goal);
            if(v > best + 0.00005)
            {
               best = v;
               want = w;
               improved = true;
            }
         }
         i = i + 1;
      }
   }
   return {want:want,score:best};
}
function XsPlanLook(list, goal)
{
   var cand = XsSlotList(list,goal);
   var plain = XsClimb({},cand,goal);
   var seed = {};
   var first = [36,41,32,30];
   var i = 0;
   var l;
   while(i < first.length)
   {
      l = cand[first[i]];
      if(l != undefined && l.length > 0)
      {
         seed[first[i]] = l[0];
      }
      i = i + 1;
   }
   var padded = XsClimb(seed,cand,goal);
   // on a tie the start with the padded layers wins: padded hose rather than plain, and so on
   var best = padded.score > plain.score - 0.00005 ? padded : plain;
   // What is worn now, by the same sum. A plan that is not better than it changes nothing.
   // Not for stealth while a piece stealth never wears is on (helmet, mail, plate, sleeves,
   // leg armour, spurs): that comes off whatever the sum says, and the game's number judges.
   var now = {};
   var keep = true;
   var s;
   i = 0;
   while(i < list.length)
   {
      if(XsWorn(list[i]))
      {
         s = list[i].XSlot;
         now[s] = list[i];
         if(goal == 2 && (s == 34 || s == 37 || s == 38 || s == 39 || s == 42 || s == 43))
         {
            keep = false;
         }
      }
      i = i + 1;
   }
   if(keep && XsLook(now,goal) >= best.score - 0.00005)
   {
      return now;
   }
   return best.want;
}
function XsWeaponScore(item)
{
   var _loc1_ = 0;
   if(item.X4 > _loc1_)
   {
      _loc1_ = item.X4;
   }
   if(item.X5 > _loc1_)
   {
      _loc1_ = item.X5;
   }
   if(item.X6 > _loc1_)
   {
      _loc1_ = item.X6;
   }
   return _loc1_;
}
function XsUsable(item)
{
   if(item.Health < 0.1 && !XsWorn(item))
   {
      return false;
   }
   if(g_XsStrength != undefined && item.XStr > g_XsStrength)
   {
      return false;
   }
   if(g_XsAgility != undefined && item.XAgi > g_XsAgility)
   {
      return false;
   }
   return true;
}
function XsWeaponPlan()
{
   var one;
   var two;
   var shield;
   var wornShield;
   var oneScore = 0;
   var twoScore = 0;
   var shieldScore = 0;
   var _loc2_ = function(it)
   {
      if(it.IsHeading || it.XKind != "W" || !_root.g_Data.IsOwnerPlayer(it.InventoryId))
      {
         return undefined;
      }
      var _loc3_ = it.XWClass;
      var _loc4_ = _root.XsWorn(it) ? 0.001 : 0;
      var _loc2_;
      if(_loc3_ == 8)
      {
         if(_root.XsWorn(it))
         {
            wornShield = it;
         }
         if(_root.XsUsable(it) && it.MainStat + _loc4_ > shieldScore)
         {
            shieldScore = it.MainStat + _loc4_;
            shield = it;
         }
         return undefined;
      }
      if(!_root.XsUsable(it) || it.MainStat <= 0)
      {
         return undefined;
      }
      _loc2_ = _root.XsWeaponScore(it) + _loc4_;
      if(_loc3_ == 4)
      {
         if(_loc2_ > twoScore)
         {
            twoScore = _loc2_;
            two = it;
         }
      }
      else if(_loc3_ == 1 || _loc3_ == 2 || _loc3_ == 3 || _loc3_ == 5 || _loc3_ == 6 || _loc3_ == 16)
      {
         if(_loc2_ > oneScore)
         {
            oneScore = _loc2_;
            one = it;
         }
      }
   };
   g_Data.Childrens.Call(_loc2_);
   var res = {};
   if(two != undefined && (one == undefined || twoScore > oneScore * 1.2))
   {
      res.main = two;
      res.dropShield = wornShield;
   }
   else
   {
      res.main = one;
      res.shield = shield;
   }
   return res;
}
