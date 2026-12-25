// What the mod draws around the inventory list: header icons and sort marks, the auto equip
// buttons, the outfit pickers and status line in the bottom bar, and the column lines.
// Spliced into the inventory list's main script by build.py (see tools/scripts/splice.py).
function XsSetHeaderState(sortId, selected)
{
   var _loc2_ = g_Content.sortContainer["sort" + Math.floor(sortId / 2)];
   if(_loc2_ == undefined || _loc2_.mark == undefined)
   {
      return undefined;
   }
   var _loc1_ = _loc2_.mark;
   _loc1_.clear();
   if(!selected)
   {
      return undefined;
   }
   _loc1_.beginFill(15259808,100);
   if(sortId % 2 == 0)
   {
      _loc1_.moveTo(-12,26);
      _loc1_.lineTo(12,26);
      _loc1_.lineTo(0,38);
      _loc1_.lineTo(-12,26);
   }
   else
   {
      _loc1_.moveTo(-12,38);
      _loc1_.lineTo(12,38);
      _loc1_.lineTo(0,26);
      _loc1_.lineTo(-12,38);
   }
   _loc1_.endFill();
}
function XsMakeIcon(parent, index, size, top)
{
   var _loc5_ = parent.createEmptyMovieClip("icon" + index,10 + index);
   _loc5_._xscale = size / 64 * 100;
   _loc5_._yscale = size / 64 * 100;
   _loc5_._x = (- size) / 2;
   _loc5_._y = top;
   var _loc4_ = _loc5_.createEmptyMovieClip("clip",1);
   var _loc3_ = _loc4_.createEmptyMovieClip("img",1);
   var _loc6_ = new MovieClipLoader();
   var _loc2_;
   if(index < 4)
   {
      _loc6_.loadClip("img://Libs/UI/Textures/Icons/RPG/" + g_XsIcons[index] + "_icon.dds",_loc3_);
   }
   else
   {
      _loc3_._x = -64 * (index - 4);
      _loc6_.loadClip("img://Libs/UI/Textures/Apse/attack_mode.dds",_loc3_);
      _loc2_ = _loc5_.createEmptyMovieClip("mask",2);
      _loc2_.beginFill(0,100);
      _loc2_.moveTo(0,0);
      _loc2_.lineTo(64,0);
      _loc2_.lineTo(64,64);
      _loc2_.lineTo(0,64);
      _loc2_.lineTo(0,0);
      _loc2_.endFill();
      _loc4_.setMask(_loc2_);
   }
   return _loc5_;
}
function XsNoteFormat(field)
{
   if(g_XsRowFormat != undefined || field == undefined)
   {
      return undefined;
   }
   g_XsRowFormat = field.getNewTextFormat();
   g_XsRowEmbed = field.embedFonts;
}
function XsLabel(parent, name, depth, x, y, w, h, align, scale)
{
   parent.createTextField(name,depth,x,y,w,h);
   var _loc2_ = parent[name];
   _loc2_.selectable = false;
   var _loc1_ = new TextFormat();
   _loc1_.font = g_XsRowFormat.font;
   _loc1_.size = Math.round(g_XsRowFormat.size * scale);
   _loc1_.align = align;
   _loc1_.color = 16777215;
   _loc2_.embedFonts = g_XsRowEmbed;
   _loc2_.setNewTextFormat(_loc1_);
   _loc2_.xsFormat = _loc1_;
   return _loc2_;
}
function XsSetLabel(field, text)
{
   field.text = text;
   field.setTextFormat(field.xsFormat);
}
function XsSay(text)
{
   if(g_XsRowFormat == undefined)
   {
      return undefined;
   }
   var _loc1_ = g_Content.bottomContainer.xsStatus;
   if(_loc1_ == undefined)
   {
      _loc1_ = XsLabel(g_Content.bottomContainer,"xsStatus",900,30,-2,620,70,"left",0.8);
   }
   XsSetLabel(_loc1_,text);
}
function XsOutfitShow(k)
{
   var _loc2_ = g_Content.bottomContainer["xsPick" + k];
   var _loc1_ = 0;
   while(_loc1_ < 4)
   {
      _loc2_["goal" + _loc1_]._visible = _loc1_ == g_XsOutfitGoals[k];
      _loc1_ = _loc1_ + 1;
   }
}
function XsHitBox(mc, x0, y0, x1, y1, framed)
{
   if(framed)
   {
      mc.lineStyle(2,13152368,70);
   }
   mc.beginFill(0,framed ? 25 : 0);
   mc.moveTo(x0,y0);
   mc.lineTo(x1,y0);
   mc.lineTo(x1,y1);
   mc.lineTo(x0,y1);
   mc.lineTo(x0,y0);
   mc.endFill();
}
function XsImage(parent, name, depth, url, size, cellX)
{
   var _loc3_ = parent.createEmptyMovieClip(name,depth);
   _loc3_._xscale = size / 64 * 100;
   _loc3_._yscale = size / 64 * 100;
   _loc3_._x = (- size) / 2;
   _loc3_._y = (- size) / 2;
   var _loc4_ = _loc3_.createEmptyMovieClip("clip",1);
   var _loc2_ = _loc4_.createEmptyMovieClip("img",1);
   _loc2_._x = - cellX;
   var _loc5_ = new MovieClipLoader();
   _loc5_.loadClip(url,_loc2_);
   var _loc1_ = _loc3_.createEmptyMovieClip("mask",2);
   _loc1_.beginFill(0,100);
   _loc1_.moveTo(0,0);
   _loc1_.lineTo(64,0);
   _loc1_.lineTo(64,64);
   _loc1_.lineTo(0,64);
   _loc1_.lineTo(0,0);
   _loc1_.endFill();
   _loc4_.setMask(_loc1_);
   return _loc3_;
}
function XsTip(mc, key)
{
   mc.tooltip = key;
   mc.onRollOver = function()
   {
      if(_root.g_ActiveState)
      {
         flash.external.ExternalInterface.call("onShowTooltip",this.tooltip);
      }
      var _loc3_ = function()
      {
         flash.external.ExternalInterface.call("onHideTooltip",this.tooltip);
         delete this.onRollOut;
         delete this.onReleaseOutside;
         delete this.onReleaseOutsideAux;
      };
      this.onRollOut = _loc3_;
      this.onReleaseOutside = _loc3_;
      this.onReleaseOutsideAux = _loc3_;
   };
}
function XsInitOutfits()
{
   if(g_XsOutfitsMade || g_XsRowFormat == undefined)
   {
      return undefined;
   }
   g_XsOutfitsMade = true;
   var _loc6_ = g_Content.bottomContainer;
   var _loc3_ = 0;
   var _loc2_;
   var _loc4_;
   var _loc5_;
   while(_loc3_ < 3)
   {
      _loc2_ = _loc6_.createEmptyMovieClip("xsPick" + _loc3_,910 + _loc3_);
      _loc2_._x = 1230 + _loc3_ * 150;
      _loc2_._y = 30;
      _loc2_.outfit = _loc3_;
      XsHitBox(_loc2_,-34,-32,96,32,true);
      XsImage(_loc2_,"shield",1,"img://Libs/UI/Textures/Apse/outfit_shields.dds",52,_loc3_ * 64);
      _loc4_ = 0;
      while(_loc4_ < 4)
      {
         _loc5_ = XsImage(_loc2_,"goal" + _loc4_,10 + _loc4_,"img://Libs/UI/Textures/Icons/RPG/" + g_XsActIcons[_loc4_] + "_icon.dds",56,0);
         _loc5_._x += 60;
         _loc4_ = _loc4_ + 1;
      }
      _loc2_.onPress = function()
      {
         if(_root.g_ActiveState && _root.g_XsAll == undefined)
         {
            _root.g_XsOutfitGoals[this.outfit] = (_root.g_XsOutfitGoals[this.outfit] + 1) % 4;
            _root.XsOutfitShow(this.outfit);
            _root.XsSay("Outfit " + (this.outfit + 1) + ": " + _root.g_XsActNames[_root.g_XsOutfitGoals[this.outfit]]);
            Audio.Play(Audio.APSE_SORT);
         }
      };
      XsTip(_loc2_,"ui_xs_tip_pick");
      XsOutfitShow(_loc3_);
      _loc3_ = _loc3_ + 1;
   }
   _loc2_ = _loc6_.createEmptyMovieClip("xsAll",920);
   _loc2_._x = 1770;
   _loc2_._y = 30;
   XsHitBox(_loc2_,-80,-32,80,32,true);
   XsSetLabel(XsLabel(_loc2_,"label",1,-80,-26,160,56,"center",0.8),"Set all 3");
   _loc2_.onPress = function()
   {
      _root.XsAllStart();
   };
   XsTip(_loc2_,"ui_xs_tip_all");
   XsPlaceOutfits();
   XsShowActions();
}
function XsPlaceOutfits()
{
   var bar = g_Content.bottomContainer;
   if(bar.xsPick0 == undefined)
   {
      return undefined;
   }
   var field = bar.weight.tField;
   var align = field.getTextFormat().align;
   var textEnd = field._x + field.textWidth + 4;
   if(align == "right")
   {
      textEnd = field._x + field._width;
   }
   else if(align == "center")
   {
      textEnd = field._x + (field._width + field.textWidth) / 2;
   }
   var first = bar.weight._x + textEnd * bar.weight._xscale / 100 + 60;
   if(isNaN(first) || first < 1230)
   {
      first = 1230;
   }
   var step = (1594 - first) / 2;
   if(step > 150)
   {
      step = 150;
   }
   if(step < 110)
   {
      step = 110;
   }
   var k = 0;
   while(k < 3)
   {
      bar["xsPick" + k]._x = first + k * step;
      k = k + 1;
   }
}
function XsInitActions()
{
   g_XsOutfitGoals = [0,1,2];
   g_XsOutfitsMade = false;
   g_XsActIcons = ["derived_mgt","derived_charisma","skill_stealth","stat_lvl"];
   g_XsActNames = ["Best protection","Best charisma","Best stealth","Balanced"];
   g_XsActTips = ["ui_xs_tip_protection","ui_xs_tip_charisma","ui_xs_tip_stealth","ui_xs_tip_balanced"];
   g_XsClientId = 0;
   var _loc4_ = g_Content.sortContainer;
   var _loc3_ = 0;
   var _loc2_;
   var _loc5_;
   var _loc6_;
   while(_loc3_ < 4)
   {
      _loc2_ = _loc4_.createEmptyMovieClip("xsAct" + _loc3_,600 + _loc3_);
      _loc2_._x = 360 + _loc3_ * 86;
      _loc2_._y = 40;
      _loc2_.goal = _loc3_;
      _loc2_.tooltip = g_XsActTips[_loc3_];
      _loc2_.lineStyle(2,13152368,70);
      _loc2_.beginFill(0,25);
      _loc2_.moveTo(-38,-36);
      _loc2_.lineTo(38,-36);
      _loc2_.lineTo(38,36);
      _loc2_.lineTo(-38,36);
      _loc2_.lineTo(-38,-36);
      _loc2_.endFill();
      _loc5_ = _loc2_.createEmptyMovieClip("icon",1);
      _loc5_._xscale = 100;
      _loc5_._yscale = 100;
      _loc5_._x = -32;
      _loc5_._y = -32;
      _loc6_ = new MovieClipLoader();
      _loc6_.loadClip("img://Libs/UI/Textures/Icons/RPG/" + g_XsActIcons[_loc3_] + "_icon.dds",_loc5_.createEmptyMovieClip("img",1));
      _loc2_.onPress = function()
      {
         _root.XsEquipGoal(this.goal,false);
      };
      _loc2_.onRollOver = function()
      {
         if(_root.g_ActiveState)
         {
            flash.external.ExternalInterface.call("onShowTooltip",this.tooltip);
         }
         var _loc3_ = function()
         {
            flash.external.ExternalInterface.call("onHideTooltip",this.tooltip);
            delete this.onRollOut;
            delete this.onReleaseOutside;
            delete this.onReleaseOutsideAux;
         };
         this.onRollOut = _loc3_;
         this.onReleaseOutside = _loc3_;
         this.onReleaseOutsideAux = _loc3_;
      };
      _loc3_ = _loc3_ + 1;
   }
}
function XsShowActions()
{
   var _loc1_ = 0;
   while(_loc1_ < 4)
   {
      g_Content.sortContainer["xsAct" + _loc1_]._visible = g_Mode == InvEnum.MODE_PLAYER && g_XsButtons != false;
      _loc1_ = _loc1_ + 1;
   }
   var _loc2_ = g_Mode == InvEnum.MODE_PLAYER;
   var _loc3_ = _loc2_ && g_XsButtons != false;
   g_Content.bottomContainer.xsPick0._visible = _loc3_;
   g_Content.bottomContainer.xsPick1._visible = _loc3_;
   g_Content.bottomContainer.xsPick2._visible = _loc3_;
   g_Content.bottomContainer.xsAll._visible = _loc3_;
   g_Content.bottomContainer.xsStatus._visible = _loc2_;
}
// Puts the header buttons where the columns are: the game's six at the mod's places or, with no
// column chosen, back where the game had them; the mod's seven shown or hidden to match.
function XsPlaceHeaders()
{
   var _loc3_ = g_Content.sortContainer;
   if(g_XsSortHome == undefined)
   {
      return undefined;
   }
   var _loc4_ = ItemView.XS_MASK > 0;
   var _loc5_ = [ItemView.XS_EQUIP_X,ItemView.XS_AMOUNT_X,ItemView.XS_STAT_X,ItemView.XS_HEALTH_X,ItemView.XS_WEIGHT_X,ItemView.XS_PRICE_X];
   var _loc1_ = 0;
   while(_loc1_ < 6)
   {
      _loc3_["sort" + (_loc1_ + 1)]._x = !_loc4_ ? g_XsSortHome[_loc1_] : _loc5_[_loc1_];
      _loc1_ = _loc1_ + 1;
   }
   var _loc2_;
   _loc1_ = 0;
   while(_loc1_ < 7)
   {
      _loc2_ = _loc3_["sort" + (8 + _loc1_)];
      _loc2_._visible = ItemView.XS_X[_loc1_] > 0;
      if(_loc2_._visible)
      {
         _loc2_._x = ItemView.XS_X[_loc1_];
      }
      _loc1_ = _loc1_ + 1;
   }
}
// The player's choice, from the script (see fc_xsSetOptions in job.as): which of the seven
// columns show (mask, bit i for column i) and whether the mod's buttons do. Called every time
// the list becomes active; does nothing when the choice is the one already showing.
function XsApplyOptions(mask, buttons)
{
   if(isNaN(mask) || mask < 0 || mask > 127)
   {
      mask = 127;
   }
   var _loc2_ = buttons != 0;
   if(g_XsButtons !== _loc2_)
   {
      g_XsButtons = _loc2_;
      XsShowActions();
   }
   if(ItemView.XS_MASK == mask)
   {
      return undefined;
   }
   ItemView.XS_MASK = mask;
   ItemView.XsLayout(mask);
   XsPlaceHeaders();
   g_XsLinesWide = undefined;
   if(g_Data == undefined)
   {
      return undefined;
   }
   if(!ItemView.XsSortShown(g_Data.CurrentSort))
   {
      g_Data.SetSort(InvEnum.SORT_NAME_ASC,false,UpdateSortButtons);
   }
   else
   {
      g_Data.DataChanged();
   }
}
function XsLines(wide)
{
   if(g_XsLinesWide === wide)
   {
      return undefined;
   }
   if(!wide && g_XsLineClips == undefined)
   {
      // the game's lines have not been touched: nothing to put back
      g_XsLinesWide = wide;
      return undefined;
   }
   var box = g_Content.parentList.inside;
   var c;
   var i;
   var j;
   var k;
   var t;
   var first;
   if(g_XsLineClips == undefined)
   {
      g_XsLineClips = [];
      g_XsLineHome = [];
      for(k in box)
      {
         c = box[k];
         if(typeof c == "movieclip" && c._parent == box && c != box.content && Math.abs(c._y - 33) < 3 && c._x > 900)
         {
            g_XsLineClips.push(c);
         }
      }
      if(g_XsLineClips.length == 0)
      {
         i = 5;
         while(i <= 15)
         {
            c = box.getInstanceAtDepth(i - 16384);
            if(c == undefined)
            {
               c = box.getInstanceAtDepth(i);
            }
            if(c != undefined && typeof c == "movieclip" && c._parent == box && c != box.content && Math.abs(c._y - 33) < 3 && c._x > 900)
            {
               g_XsLineClips.push(c);
            }
            i += 2;
         }
      }
      i = 1;
      while(i < g_XsLineClips.length)
      {
         j = i;
         while(j > 0 && g_XsLineClips[j - 1]._x > g_XsLineClips[j]._x)
         {
            t = g_XsLineClips[j];
            g_XsLineClips[j] = g_XsLineClips[j - 1];
            g_XsLineClips[j - 1] = t;
            j--;
         }
         i++;
      }
      i = 0;
      while(i < g_XsLineClips.length)
      {
         g_XsLineHome.push(g_XsLineClips[i]._x);
         i++;
      }
      first = g_XsLineClips[0];
      i = 0;
      while(first != undefined && g_XsLineClips.length < ItemView.XS_COUNT + ItemView.XS_TAIL.length && i < 20)
      {
         first.duplicateMovieClip("xsLine" + i,3000 + i);
         c = box["xsLine" + i];
         if(c != undefined)
         {
            c._y = first._y;
            c._xscale = first._xscale;
            c._yscale = first._yscale;
            g_XsLineClips.push(c);
         }
         i++;
      }
   }
   g_XsLinesWide = wide;
   i = 0;
   while(i < g_XsLineClips.length)
   {
      c = g_XsLineClips[i];
      if(wide)
      {
         c._visible = i < ItemView.XS_LINES.length;
         if(c._visible)
         {
            c._x = ItemView.XS_LINES[i];
         }
      }
      else if(i < g_XsLineHome.length)
      {
         c._visible = true;
         c._x = g_XsLineHome[i];
      }
      else
      {
         c._visible = false;
      }
      i++;
   }
}
function XsInitHeaders()
{
   XsInitActions();
   g_XsIcons = ["character_charisma","character_conspicuousness","character_visibility","character_noise"];
   g_XsTips = ["ui_charisma","ui_conspicuousness","ui_visibility","ui_noise","ui_armor_stab","ui_armor_slash","ui_armor_blunt"];
   var _loc5_ = g_Content.sortContainer;
   g_XsSortHome = [_loc5_.sort1._x,_loc5_.sort2._x,_loc5_.sort3._x,_loc5_.sort4._x,_loc5_.sort5._x,_loc5_.sort6._x];
   var _loc3_ = 0;
   var _loc2_;
   while(_loc3_ < 7)
   {
      _loc2_ = _loc5_.createEmptyMovieClip("sort" + (8 + _loc3_),500 + _loc3_);
      _loc2_._x = ItemView.XS_X[_loc3_];
      _loc2_._y = 40;
      _loc2_.sortId = 16 + _loc3_ * 2;
      _loc2_.tooltip = g_XsTips[_loc3_];
      _loc2_.beginFill(0,0);
      _loc2_.moveTo(-38,-36);
      _loc2_.lineTo(38,-36);
      _loc2_.lineTo(38,40);
      _loc2_.lineTo(-38,40);
      _loc2_.lineTo(-38,-36);
      _loc2_.endFill();
      if(_loc3_ < 4)
      {
         XsMakeIcon(_loc2_,_loc3_,68,-38);
      }
      else
      {
         XsMakeIcon(_loc2_,_loc3_,60,-34);
      }
      _loc2_.createEmptyMovieClip("mark",2);
      _loc2_.onPress = function()
      {
         if(_root.g_ActiveState)
         {
            _root.g_Data.SetSort(this.sortId,true,_root.UpdateSortButtons);
         }
      };
      _loc2_.onRollOver = function()
      {
         if(_root.g_ActiveState)
         {
            flash.external.ExternalInterface.call("onShowTooltip",this.tooltip);
         }
         var _loc3_ = function()
         {
            flash.external.ExternalInterface.call("onHideTooltip",this.tooltip);
            delete this.onRollOut;
            delete this.onReleaseOutside;
            delete this.onReleaseOutsideAux;
         };
         this.onRollOut = _loc3_;
         this.onReleaseOutside = _loc3_;
         this.onReleaseOutsideAux = _loc3_;
      };
      _loc3_ = _loc3_ + 1;
   }
   XsPlaceHeaders();
}
