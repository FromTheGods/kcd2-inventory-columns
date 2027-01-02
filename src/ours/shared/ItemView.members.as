   // Members added to the game's ItemView class (one list row): where the columns sit and how a
   // row shows the seven numbers. Spliced into the class by build.py (see tools/scripts/splice.py).
   static var XS_COUNT = 7;
   static var XS_X = [766,842,918,994,1070,1146,1222];
   static var XS_NAME_WIDTH = 395;
   static var XS_EQUIP_X = 1310;
   static var XS_AMOUNT_X = 1401;
   static var XS_STAT_X = 1483;
   static var XS_HEALTH_X = 1565;
   static var XS_WEIGHT_X = 1661;
   static var XS_PRICE_X = 1781;
   static var XS_LINES = [728,804,880,956,1032,1108,1184,1260,1360,1442,1524,1606,1716];
   static var XS_T_X = 392;
   // The wide list with only some of the seven columns (see XsLayout): the chosen ones stand
   // together at the right end of the seven-column band, and the name gets the room.
   static var XS_BAND_END = 1260;
   static var XS_CELL = 76;
   static var XS_TAIL = [1260,1360,1442,1524,1606,1716];
   static var XS_NAME_GAP = 333;
   static var XS_NAME_MAX = 700;
   static var XS_HOME = null;
   // The player's choice of columns: bit i is set when column i (0 charisma ... 6 blunt) shows.
   static var XS_MASK = 127;
   static var XS_T_NAME = 215;
   // The hand button's setting: 0 everything shows, 1 only stolen things, 2 no stolen things. Set by
   // XsStolenShow (chrome.as, and headers.as on the chest screen).
   static var XS_STOLEN = 0;
   // Whether the list leaves this one out. The game's Stolen is the frame of the hand on the row:
   // 0 no hand, 1 and 2 the red and the white one.
   static function XsHides(item)
   {
      if(!(ItemView.XS_STOLEN > 0) || item.IsHeading || (item.Stolen > 0) == (ItemView.XS_STOLEN == 1))
      {
         return false;
      }
      // what is picked to sell or buy always shows: no deal with a part of it out of sight
      return !(item.IsSelected && (_root.g_Mode == InvEnum.MODE_SHOP_PLAYER || _root.g_Mode == InvEnum.MODE_SHOP_TRADER));
   }
   // The stolen filter's button, the same on the inventory and the chest screen: a framed box of
   // half its width each way, a layer that is lit while the filter is on, and the red hand.
   static function XsDrawHand(mc, half)
   {
      mc.lineStyle(2,13152368,70);
      mc.beginFill(0,25);
      ItemView.XsBox(mc,- half,half);
      mc.endFill();
      mc.createEmptyMovieClip("lit",1);
      // the red hand of the game's own rows: 48 by 46 at the top right of a 512 by 128 picture
      var icon = mc.createEmptyMovieClip("icon",2);
      icon._xscale = half / 36 * 120;
      icon._yscale = half / 36 * 120;
      icon._x = half / 36 * -29;
      icon._y = half / 36 * -28;
      var clip = icon.createEmptyMovieClip("clip",1);
      var img = clip.createEmptyMovieClip("img",1);
      img._x = -464;
      var loader = new MovieClipLoader();
      loader.loadClip("img://Libs/UI/Textures/Apse/item.dds",img);
      var mask = icon.createEmptyMovieClip("mask",2);
      mask.beginFill(0,100);
      mask.moveTo(0,0);
      mask.lineTo(48,0);
      mask.lineTo(48,46);
      mask.lineTo(0,46);
      mask.lineTo(0,0);
      mask.endFill();
      clip.setMask(mask);
      mc.createEmptyMovieClip("bar",3);
      mc.tooltip = "ui_xs_tip_stolen";
   }
   // Shows on the button which setting it is on: plain, lit, or lit with a bar across the hand.
   // The hover text says it too.
   static function XsLightHand(mc, half, mode)
   {
      mc.tooltip = mode == 1 ? "ui_xs_tip_stolen_only" : (mode == 2 ? "ui_xs_tip_stolen_hidden" : "ui_xs_tip_stolen");
      mc.bar.clear();
      if(mode == 2)
      {
         // a dark edge under it, so it stands out on the red
         mc.bar.lineStyle(14 * half / 36,0,100);
         mc.bar.moveTo(-0.7 * half,0.7 * half);
         mc.bar.lineTo(0.7 * half,-0.7 * half);
         mc.bar.lineStyle(7 * half / 36,15259808,100);
         mc.bar.moveTo(-0.7 * half,0.7 * half);
         mc.bar.lineTo(0.7 * half,-0.7 * half);
      }
      mc.lit.clear();
      if(mode > 0)
      {
         mc.lit.lineStyle(4 * half / 36,15259808,100);
         mc.lit.beginFill(15259808,30);
         ItemView.XsBox(mc.lit,- half,half);
         mc.lit.endFill();
      }
   }
   // After a press, with the text that was up: the new one takes its place. Only a press may do this,
   // as only then the mouse is sure to be on the button (a screen closed under it leaves no sign).
   static function XsSwapTip(mc, was)
   {
      if(mc.tooltip != was)
      {
         flash.external.ExternalInterface.call("onHideTooltip",was);
         flash.external.ExternalInterface.call("onShowTooltip",mc.tooltip);
      }
   }
   static function XsBox(mc, from, to)
   {
      mc.moveTo(from,from);
      mc.lineTo(to,from);
      mc.lineTo(to,to);
      mc.lineTo(from,to);
      mc.lineTo(from,from);
   }
   function XsNarrow()
   {
      return _root.g_Mode >= InvEnum.MODE_STORE;
   }
   static function XsColumnOn(i)
   {
      return (ItemView.XS_MASK >> i & 1) == 1;
   }
   // Whether the list may be sorted by this: always for the game's own sorts, and for one of the
   // mod's (two per column from InventoryData.XS_SORT_FIRST) only while its column shows.
   static function XsSortShown(sort)
   {
      if(sort < InventoryData.XS_SORT_FIRST || sort > InventoryData.XS_SORT_LAST)
      {
         return true;
      }
      return InventoryData.XsEnabled() && ItemView.XsColumnOn(Math.floor((sort - InventoryData.XS_SORT_FIRST) / 2));
   }
   // For "next sort" and "previous sort" (dir 1 or -1): steps past the sorts of columns that do
   // not show. Past the last one it is the game's first sort, before the first its last.
   static function XsSkip(sort, dir)
   {
      var n = 0;
      while(!ItemView.XsSortShown(sort) && n < 20)
      {
         sort += dir;
         n = n + 1;
      }
      if(sort > InventoryData.XS_SORT_LAST)
      {
         return InvEnum.SORT_NAME_ASC;
      }
      if(sort > InvEnum.SORT_PRICE_ASC && sort < InventoryData.XS_SORT_FIRST)
      {
         return InvEnum.SORT_PRICE_ASC;
      }
      return sort;
   }
   // Works out where the wide list's columns stand for a choice of columns: mask has bit i set
   // when column i (0 charisma ... 6 blunt) shows. XS_X[i] is -1 for a column that does not.
   // With all seven this gives the numbers the statics above start with.
   static function XsLayout(mask)
   {
      var n = 0;
      var i = 0;
      while(i < ItemView.XS_COUNT)
      {
         if((mask >> i & 1) == 1)
         {
            n = n + 1;
         }
         i = i + 1;
      }
      var left = ItemView.XS_BAND_END - ItemView.XS_CELL * n;
      var x = [];
      var lines = [];
      var k = 0;
      i = 0;
      while(i < ItemView.XS_COUNT)
      {
         if((mask >> i & 1) == 1)
         {
            lines.push(left + ItemView.XS_CELL * k);
            x.push(left + ItemView.XS_CELL * k + ItemView.XS_CELL / 2);
            k = k + 1;
         }
         else
         {
            x.push(-1);
         }
         i = i + 1;
      }
      i = 0;
      while(i < ItemView.XS_TAIL.length)
      {
         lines.push(ItemView.XS_TAIL[i]);
         i = i + 1;
      }
      var w = left - ItemView.XS_NAME_GAP;
      if(w > ItemView.XS_NAME_MAX)
      {
         w = ItemView.XS_NAME_MAX;
      }
      ItemView.XS_X = x;
      ItemView.XS_LINES = lines;
      ItemView.XS_NAME_WIDTH = w;
   }
   // The game's own places for a row's six cells, noted from the first wide row before the mod
   // moves any, so that a list with no columns chosen can be put back as the game had it.
   function XsNoteHome(mc)
   {
      if(ItemView.XS_HOME == null)
      {
         ItemView.XS_HOME = [mc.outfitPresence._x,mc.amount._x,mc.stat._x,mc.health._x,mc.weight._x,mc.price._x];
      }
   }
   function XsGoHome(mc)
   {
      var h = ItemView.XS_HOME;
      if(h == null)
      {
         return undefined;
      }
      mc.outfitPresence._x = h[0];
      mc.amount._x = h[1];
      mc.stat._x = h[2];
      mc.health._x = h[3];
      mc.weight._x = h[4];
      mc.price._x = h[5];
   }
   function XsColor(mc)
   {
      if(mc.IsFocused)
      {
         return ColorScheme.Get(ColorScheme.T_FOCUS);
      }
      return ColorScheme.Get(!this.XsNarrow() ? ColorScheme.T_LIGHT : ColorScheme.T_DARK);
   }
   function XsRowNarrow(mc, dataO)
   {
      var f = mc.xs0;
      if(f == undefined)
      {
         mc.stat.duplicateMovieClip("xs0",2000);
         f = mc.xs0;
      }
      f._x = ItemView.XS_T_X;
      f._y = mc.stat._y;
      f._visible = true;
      f.gotoAndStop(!mc.IsFocused ? 2 : 1);
      var v = dataO["X" + _root.g_XsShown];
      TextExtension.setText(v == undefined || v <= -99990 ? "" : String(v),f.tField,this.XsColor(mc));
   }
   function XsHide(mc)
   {
      var i = 0;
      while(i < ItemView.XS_COUNT)
      {
         if(mc["xs" + i] != undefined)
         {
            mc["xs" + i]._visible = false;
         }
         i = i + 1;
      }
   }
   function XsRow(mc, dataO)
   {
      if(!this.XsNarrow())
      {
         // The list's font, and the bottom bar that is made with it (outfit pickers, status
         // line). The Columns panel needs the font too, so this does not wait for a column to
         // show: with none chosen, F11 could not open the panel again (seen in game, 0.14.0).
         _root.XsNoteFormat(mc.stat.tField);
         _root.XsInitOutfits();
      }
      if(!InventoryData.XsEnabled())
      {
         _root.XsLines(false);
         this.XsHide(mc);
         if(!this.XsNarrow())
         {
            this.XsGoHome(mc);
         }
         return undefined;
      }
      if(this.XsNarrow())
      {
         _root.XsLines(false);
         this.XsRowNarrow(mc,dataO);
         return undefined;
      }
      this.XsNoteHome(mc);
      _root.XsLines(true);
      mc.outfitPresence._x = ItemView.XS_EQUIP_X;
      mc.amount._x = ItemView.XS_AMOUNT_X;
      mc.stat._x = ItemView.XS_STAT_X;
      mc.health._x = ItemView.XS_HEALTH_X;
      mc.weight._x = ItemView.XS_WEIGHT_X;
      mc.price._x = ItemView.XS_PRICE_X;
      var color = this.XsColor(mc);
      var i = 0;
      var f;
      var v;
      while(i < ItemView.XS_COUNT)
      {
         f = mc["xs" + i];
         if(ItemView.XS_X[i] < 0)
         {
            if(f != undefined)
            {
               f._visible = false;
            }
         }
         else
         {
            if(f == undefined)
            {
               mc.stat.duplicateMovieClip("xs" + i,2000 + i);
               f = mc["xs" + i];
            }
            f._x = ItemView.XS_X[i];
            f._y = mc.stat._y;
            f._visible = true;
            v = dataO["X" + i];
            TextExtension.setText(v == undefined || v <= -99990 ? "" : String(v),f.tField,color);
         }
         i = i + 1;
      }
   }
   function XsRecolor(mc)
   {
      if(!InventoryData.XsEnabled())
      {
         return undefined;
      }
      var color = this.XsColor(mc);
      var narrow = this.XsNarrow();
      var i = 0;
      var f;
      var t;
      while(i < ItemView.XS_COUNT)
      {
         f = mc["xs" + i];
         if(f != undefined)
         {
            t = f.tField.text;
            if(narrow)
            {
               f.gotoAndStop(!mc.IsFocused ? 2 : 1);
            }
            TextExtension.setText(t,f.tField,color);
         }
         i = i + 1;
      }
   }
