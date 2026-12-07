// Auto equip, the planner: which pieces make the best outfit for a goal.
// Goals: 0 protection, 1 charisma, 2 stealth, 3 balanced. Reads the list's rows, changes nothing.
// Spliced into the inventory list's main script by build.py (see tools/scripts/splice.py).
function XsScore(item, goal)
{
   var _loc6_ = -99990;
   var _loc5_ = (item.X4 <= _loc6_ ? 0 : item.X4) + (item.X5 <= _loc6_ ? 0 : item.X5) + (item.X6 <= _loc6_ ? 0 : item.X6);
   var _loc4_ = item.X0 <= _loc6_ ? 0 : item.X0;
   var _loc3_ = item.X3 <= _loc6_ ? 0 : item.X3;
   var _loc2_;
   if(goal == 0)
   {
      _loc2_ = 1 + _loc5_ + _loc4_ * 0.01;
   }
   else if(goal == 1)
   {
      _loc2_ = 1 + _loc4_ + _loc5_ * 0.001;
   }
   else if(goal == 2)
   {
      _loc2_ = 301 - (_loc3_ + (item.X2 <= _loc6_ ? 50 : item.X2) + (item.X1 <= _loc6_ ? 50 : item.X1));
   }
   else
   {
      _loc2_ = 1 + _loc5_ / 3 + _loc4_ * 2 - _loc3_ * 0.5;
      if(_loc2_ < 0.5)
      {
         _loc2_ = 0.5;
      }
   }
   if(XsWorn(item))
   {
      _loc2_ += 0.0001;
   }
   return _loc2_;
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
function XsBest(list, goal, slot, noFeet)
{
   var _loc5_;
   var _loc4_ = 0;
   var _loc2_ = 0;
   var _loc1_;
   var _loc3_;
   while(_loc2_ < list.length)
   {
      _loc1_ = list[_loc2_];
      if(_loc1_.XSlot == slot && XsUsable(_loc1_) && !(noFeet && XsFeet(_loc1_)))
      {
         _loc3_ = XsScore(_loc1_,goal);
         if(_loc3_ > _loc4_)
         {
            _loc4_ = _loc3_;
            _loc5_ = _loc1_;
         }
      }
      _loc2_ = _loc2_ + 1;
   }
   return _loc5_;
}
function XsVal(item, goal)
{
   return item != undefined ? XsScore(item,goal) : 0;
}
function XsPlan(list, goal)
{
   var want = {};
   var b = {};
   var _loc4_ = [7,8,18,19,22,23,30,31,32,33,34,35,36,37,38,39,40,41,42,43];
   var _loc3_ = 0;
   while(_loc3_ < _loc4_.length)
   {
      b[_loc4_[_loc3_]] = XsBest(list,goal,_loc4_[_loc3_]);
      _loc3_ = _loc3_ + 1;
   }
   if(goal == 2)
   {
      b[34] = undefined;
      b[37] = undefined;
      b[38] = undefined;
      b[39] = undefined;
      b[42] = undefined;
      b[43] = undefined;
   }
   var _loc7_ = XsVal(b[32],goal) + XsVal(b[34],goal);
   var _loc6_ = XsVal(b[31],goal) + XsVal(b[33],goal);
   var _loc5_ = XsVal(b[33],goal);
   if(_loc7_ >= _loc6_ && _loc7_ >= _loc5_ && b[32] != undefined)
   {
      want[32] = b[32];
      want[34] = b[34];
   }
   else if(_loc6_ >= _loc5_)
   {
      want[31] = b[31];
      want[33] = b[33];
   }
   else
   {
      want[33] = b[33];
   }
   var _loc9_ = XsVal(b[36],goal) + XsVal(b[37],goal) + XsVal(b[38],goal) + XsVal(b[39],goal);
   if(b[36] != undefined && _loc9_ >= XsVal(b[35],goal))
   {
      want[36] = b[36];
      want[37] = b[37];
      want[38] = b[38];
      want[39] = b[39];
   }
   else
   {
      want[35] = b[35];
   }
   // Legs and footwear are one choice: a leg piece that comes with feet takes the place of
   // shoes, so it has to beat the best plain legs and the best shoes together. Spurs go on
   // shoes or on such a leg piece. On a tie the padded legs with leg armour win, then the
   // piece without feet.
   var legs = [];
   var plain42 = XsBest(list,goal,42,true);
   var plain40 = XsBest(list,goal,40,true);
   if(goal == 2)
   {
      plain42 = undefined;
   }
   if(b[41] != undefined)
   {
      legs.push({s41:b[41],s42:plain42});
      if(b[42] != plain42)
      {
         legs.push({s41:b[41],s42:b[42]});
      }
   }
   legs.push({s40:plain40});
   if(b[40] != plain40)
   {
      legs.push({s40:b[40]});
   }
   var legBest;
   var legScore = -1;
   var legFeet;
   var legNow;
   var legOne;
   var legI = 0;
   while(legI < legs.length)
   {
      legOne = legs[legI];
      legFeet = XsFeet(legOne.s40) || XsFeet(legOne.s41) || XsFeet(legOne.s42);
      legNow = XsVal(legOne.s40,goal) + XsVal(legOne.s41,goal) + XsVal(legOne.s42,goal);
      if(!legFeet)
      {
         legNow += XsVal(b[30],goal);
      }
      if(legFeet || b[30] != undefined)
      {
         legNow += XsVal(b[43],goal);
      }
      if(legNow > legScore)
      {
         legScore = legNow;
         legBest = legOne;
         legBest.feet = legFeet;
      }
      legI = legI + 1;
   }
   want[40] = legBest.s40;
   want[41] = legBest.s41;
   want[42] = legBest.s42;
   if(!legBest.feet)
   {
      want[30] = b[30];
   }
   if(legBest.feet || want[30] != undefined)
   {
      want[43] = b[43];
   }
   want[7] = b[7];
   want[8] = b[8];
   want[18] = b[18];
   want[19] = b[19];
   want[22] = b[22];
   want[23] = b[23];
   return want;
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
function XsLook(want, goal)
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
         defence += XsN(item.X4,0) + XsN(item.X5,0) + XsN(item.X6,0);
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
         charisma += imp[s] * XsN(item.X0,0);
         seen += imp[s] * (XsN(item.X1,80) + XsN(item.X2,60));
      }
   }
   var total = InventoryItem.XS_IMP_TOTAL;
   if(goal == 1)
   {
      return charisma / total + defence * 0.00001 + worn * 0.000001;
   }
   return 400 - (seen + noise) / total + worn * 0.000001;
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
   XsTidy(w);
   return w;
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
   var best = padded.score > plain.score ? padded : plain;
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
