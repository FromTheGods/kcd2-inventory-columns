// The chest and loot screen: the one extra column's header, which steps through the seven numbers,
// and the stolen filter's button.
// Spliced into that screen's main script by build.py (see tools/scripts/splice.py).
function XsHeadOf(idx)
{
   return GetMc(Number(idx)).sortContainer.xsHead;
}
function XsMark(idx, sortId)
{
   var _loc1_ = XsHeadOf(idx).mark;
   if(_loc1_ == undefined)
   {
      return undefined;
   }
   _loc1_.clear();
   if(!(sortId >= 16))
   {
      return undefined;
   }
   _loc1_.beginFill(15259808,100);
   if(sortId % 2 == 0)
   {
      _loc1_.moveTo(-6,12);
      _loc1_.lineTo(6,12);
      _loc1_.lineTo(0,18);
      _loc1_.lineTo(-6,12);
   }
   else
   {
      _loc1_.moveTo(-6,18);
      _loc1_.lineTo(6,18);
      _loc1_.lineTo(0,12);
      _loc1_.lineTo(-6,18);
   }
   _loc1_.endFill();
}
function XsLabels()
{
   var _loc1_ = 0;
   var _loc2_;
   var _loc3_;
   while(_loc1_ < 2)
   {
      _loc2_ = XsHeadOf(_loc1_);
      _loc3_ = 0;
      while(_loc3_ < 7)
      {
         _loc2_["icon" + _loc3_]._visible = _loc3_ == g_XsShown;
         _loc3_ = _loc3_ + 1;
      }
      _loc1_ = _loc1_ + 1;
   }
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
function XsShowHeaders()
{
   var _loc1_ = InventoryData.XsEnabled();
   XsHeadOf(0)._visible = _loc1_;
   XsHeadOf(1)._visible = _loc1_;
}
// The next of the chosen columns after column from; from itself when it is the only one.
function XsNextShown(from)
{
   var _loc1_ = 1;
   while(_loc1_ <= 7)
   {
      if(ItemView.XsColumnOn((from + _loc1_) % 7))
      {
         return (from + _loc1_) % 7;
      }
      _loc1_ = _loc1_ + 1;
   }
   return from;
}
function XsPress(idx)
{
   var _loc2_ = GetData(Number(idx));
   var _loc1_ = _loc2_.CurrentSort;
   var _loc3_ = g_XsShown;
   if(_loc1_ >= 16)
   {
      _loc3_ = XsNextShown(Math.floor((_loc1_ - 16) / 2));
   }
   _loc2_.SetSort(16 + _loc3_ * 2,false,_root.UpdateSortButtons);
}
// The player's choice of columns, from the script: this screen's one column steps through the
// chosen ones only, and is not there at all when none is chosen. buttons: whether the mod's
// buttons show; here that is the red hand.
function fc_xsSetOptions(columns, buttons)
{
   g_XsButtons = Number(buttons) !== 0;
   XsShowStolenButton();
   var _loc3_ = Number(columns);
   if(isNaN(_loc3_) || _loc3_ < 0 || _loc3_ > 127)
   {
      _loc3_ = 127;
   }
   if(ItemView.XS_MASK == _loc3_)
   {
      return undefined;
   }
   ItemView.XS_MASK = _loc3_;
   if(_loc3_ > 0 && !ItemView.XsColumnOn(g_XsShown))
   {
      g_XsShown = XsNextShown(g_XsShown);
   }
   XsLabels();
   XsShowHeaders();
   var _loc1_ = 0;
   var _loc2_;
   while(_loc1_ < 2)
   {
      _loc2_ = GetData(_loc1_);
      if(_loc2_ != undefined)
      {
         if(!ItemView.XsSortShown(_loc2_.CurrentSort))
         {
            _loc2_.SetSort(InvEnum.SORT_NAME_ASC,false,_root.UpdateSortButtons);
         }
         else
         {
            _loc2_.DataChanged();
         }
      }
      _loc1_ = _loc1_ + 1;
   }
}
function XsInitHeaders()
{
   g_XsIcons = ["character_charisma","character_conspicuousness","character_visibility","character_noise"];
   g_XsTips = ["ui_charisma","ui_conspicuousness","ui_visibility","ui_noise","ui_armor_stab","ui_armor_slash","ui_armor_blunt"];
   g_XsShown = 0;
   XsInitStolenButtons();
   if(ItemView.XS_MASK > 0 && !ItemView.XsColumnOn(0))
   {
      g_XsShown = XsNextShown(0);
   }
   var _loc3_ = 0;
   var _loc2_;
   var _loc4_;
   while(_loc3_ < 2)
   {
      _loc2_ = GetMc(_loc3_).sortContainer.createEmptyMovieClip("xsHead",500);
      _loc2_._x = ItemView.XS_T_X;
      _loc2_._y = 20;
      _loc2_.idx = _loc3_;
      _loc2_._visible = false;
      _loc2_.beginFill(0,0);
      _loc2_.moveTo(-30,-18);
      _loc2_.lineTo(30,-18);
      _loc2_.lineTo(30,22);
      _loc2_.lineTo(-30,22);
      _loc2_.lineTo(-30,-18);
      _loc2_.endFill();
      _loc4_ = 0;
      while(_loc4_ < 7)
      {
         if(_loc4_ < 4)
         {
            XsMakeIcon(_loc2_,_loc4_,34,-19);
         }
         else
         {
            XsMakeIcon(_loc2_,_loc4_,30,-17);
         }
         _loc4_ = _loc4_ + 1;
      }
      _loc2_.createEmptyMovieClip("mark",2);
      _loc2_.onPress = function()
      {
         _root.XsPress(this.idx);
      };
      _loc2_.onRollOver = function()
      {
         this.tip = _root.g_XsTips[_root.g_XsShown];
         flash.external.ExternalInterface.call("onShowTooltip",this.tip);
         var _loc2_ = function()
         {
            flash.external.ExternalInterface.call("onHideTooltip",this.tip);
            delete this.onRollOut;
            delete this.onReleaseOutside;
            delete this.onReleaseOutsideAux;
         };
         this.onRollOut = _loc2_;
         this.onReleaseOutside = _loc2_;
         this.onReleaseOutsideAux = _loc2_;
      };
      _loc3_ = _loc3_ + 1;
   }
   XsLabels();
}
// ---- the stolen filter ------------------------------------------------------------------------
// The red hand between the category button and the A-Z one, as on the inventory screen. One
// switch for both sides of the screen, with the same three settings: everything (0), only stolen
// things (1), no stolen things (2). (ItemView.XsHides leaves the rest out.)
function XsInitStolenButtons()
{
   var k = 0;
   var mc;
   while(k < 2)
   {
      mc = GetMc(k).sortContainer.createEmptyMovieClip("xsStolen",501);
      mc._x = 84;
      mc._y = 20;
      ItemView.XsDrawHand(mc,18);
      mc.onPress = function()
      {
         var was = this.tooltip;
         _root.XsStolenPress();
         ItemView.XsSwapTip(this,was);
      };
      mc.onRollOver = function()
      {
         flash.external.ExternalInterface.call("onShowTooltip",this.tooltip);
         var out = function()
         {
            flash.external.ExternalInterface.call("onHideTooltip",this.tooltip);
            delete this.onRollOut;
            delete this.onReleaseOutside;
            delete this.onReleaseOutsideAux;
         };
         this.onRollOut = out;
         this.onReleaseOutside = out;
         this.onReleaseOutsideAux = out;
      };
      k = k + 1;
   }
}
// Called each time the screen opens. The filter starts off: a short list with no reason the
// player remembers looks like lost items.
function XsOpened()
{
   XsMoveEnd();
   XsShowHeaders();
   XsStolenShow(0);
   XsShowStolenButton();
}
function XsShowStolenButton()
{
   var on = g_XsButtons != false;
   GetMc(0).sortContainer.xsStolen._visible = on;
   GetMc(1).sortContainer.xsStolen._visible = on;
   if(!on)
   {
      // without its button there would be no way to bring the rest back
      XsStolenShow(0);
   }
}
function XsStolenPress()
{
   XsStolenShow((ItemView.XS_STOLEN + 1) % 3);
   Audio.Play(Audio.APSE_SORT);
}
function XsStolenShow(mode)
{
   if(ItemView.XS_STOLEN == mode)
   {
      return undefined;
   }
   ItemView.XS_STOLEN = mode;
   ItemView.XsLightHand(GetMc(0).sortContainer.xsStolen,18,mode);
   ItemView.XsLightHand(GetMc(1).sortContainer.xsStolen,18,mode);
   // the side in view last, so the last focus the game hears of is the one the player sees
   var side = g_Idx == 1 ? 1 : 0;
   XsStolenRedraw(1 - side,mode);
   XsStolenRedraw(side,mode);
}
function XsStolenRedraw(idx, mode)
{
   var data = GetData(idx);
   // headings first: the list is drawn once, by the filter
   data.UpdateHeading();
   if(mode == 1 && data.CurrentFilter != InvEnum.FILTER_ALL)
   {
      // from any tab to everything stolen, so none is missed; a tab picked after that narrows it
      data.SetFilter(InvEnum.FILTER_ALL,_root.UpdateTabButtons);
   }
   else
   {
      data.FilterRuleChanged();
   }
}
