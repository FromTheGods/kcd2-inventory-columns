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
   static var XS_T_NAME = 215;
   function XsNarrow()
   {
      return _root.g_Mode >= InvEnum.MODE_STORE;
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
      if(!InventoryData.XsEnabled())
      {
         _root.XsLines(false);
         this.XsHide(mc);
         return undefined;
      }
      if(this.XsNarrow())
      {
         _root.XsLines(false);
         this.XsRowNarrow(mc,dataO);
         return undefined;
      }
      _root.XsLines(true);
      _root.XsNoteFormat(mc.stat.tField);
      _root.XsInitOutfits();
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
