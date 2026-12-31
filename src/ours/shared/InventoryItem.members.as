   // Members added to the game's InventoryItem class: the seven numbers of a row (X0 to X6), its
   // slot and archetype, its charisma once washed (XWash), and the lookups into the
   // generated tables that build.py puts in at the XS_DATA line. Spliced into the class by build.py (see tools/scripts/splice.py).
   var X0;
   var X1;
   var X2;
   var X3;
   var X4;
   var X5;
   var X6;
   var XWash;
   var XKind;
   var XSlot;
   var XStr;
   var XAgi;
   var XWClass;
   var XArch;
   static var XS_NONE = -99999;
   static var XS_MAP = null;
   static var XS_COVER = null;
   static var XS_IMPMAP = null;
   static var XS_IMP_TOTAL = 0;
   static var XS_GUARD = null;
   static var XS_PARTMAP = null;
   static var XS_EMPTY = [];
/*XS_DATA*/
   static function XsCoverBuild()
   {
      var m = {};
      var rows = InventoryItem.XS_ARCH.split(";");
      var i = 0;
      var row;
      var c;
      var parts;
      var j;
      var a;
      var pair;
      while(i < rows.length)
      {
         row = rows[i];
         c = row.indexOf(":");
         parts = row.substr(c + 1).split(",");
         a = [];
         j = 0;
         while(j < parts.length)
         {
            pair = parts[j].split(".");
            a.push(Number(pair[0]));
            a.push(Number(pair[1]));
            j = j + 1;
         }
         m[row.substr(0,c)] = a;
         i = i + 1;
      }
      InventoryItem.XS_COVER = m;
      var im = {};
      var total = 0;
      rows = InventoryItem.XS_IMP.split(",");
      i = 0;
      while(i < rows.length)
      {
         pair = rows[i].split(":");
         im[pair[0]] = Number(pair[1]);
         total += Number(pair[1]);
         i = i + 1;
      }
      InventoryItem.XS_IMPMAP = im;
      InventoryItem.XS_IMP_TOTAL = total;
      // How much of each equipment part (legs, feet, ...) an archetype covers, added up over the
      // parts: 1 for a piece that covers all of one part, 2 for leg plates that also cover the
      // feet. A piece's defence counts that many times (docs/NOTES.md, "How the game adds up defence").
      var partOf = {};
      var partImp = {};
      if(InventoryItem.XS_PART != undefined && InventoryItem.XS_PART != "")
      {
         rows = InventoryItem.XS_PART.split(",");
         i = 0;
         while(i < rows.length)
         {
            pair = rows[i].split(":");
            if(im[pair[0]] != undefined)
            {
               partOf[pair[0]] = pair[1];
               partImp[pair[1]] = (partImp[pair[1]] != undefined ? partImp[pair[1]] : 0) + im[pair[0]];
            }
            i = i + 1;
         }
      }
      var guard = {};
      var k;
      var g;
      for(k in m)
      {
         a = m[k];
         g = 0;
         j = 0;
         while(j < a.length)
         {
            if(partOf[a[j]] != undefined)
            {
               g += im[a[j]] / partImp[partOf[a[j]]];
            }
            j = j + 2;
         }
         guard[k] = g;
      }
      InventoryItem.XS_GUARD = guard;
      InventoryItem.XS_PARTMAP = partOf;
   }
   static function XsParts()
   {
      if(InventoryItem.XS_COVER == null)
      {
         InventoryItem.XsCoverBuild();
      }
      return InventoryItem.XS_PARTMAP;
   }
   static function XsGuard(arch)
   {
      if(InventoryItem.XS_COVER == null)
      {
         InventoryItem.XsCoverBuild();
      }
      var g = InventoryItem.XS_GUARD[arch];
      return g != undefined ? g : 0;
   }
   static function XsCover(arch)
   {
      if(InventoryItem.XS_COVER == null)
      {
         InventoryItem.XsCoverBuild();
      }
      var a = InventoryItem.XS_COVER[arch];
      if(a == undefined)
      {
         return InventoryItem.XS_EMPTY;
      }
      return a;
   }
   static function XsImp()
   {
      if(InventoryItem.XS_COVER == null)
      {
         InventoryItem.XsCoverBuild();
      }
      return InventoryItem.XS_IMPMAP;
   }
   static function XsBuild()
   {
      var m = {};
      var c = 0;
      var rows;
      var n;
      var i;
      var row;
      var k;
      while(c < InventoryItem.XS_DATA.length)
      {
         rows = InventoryItem.XS_DATA[c].split(";");
         n = rows.length;
         i = 0;
         while(i < n)
         {
            row = rows[i];
            k = row.substr(0,row.indexOf("|"));
            if(m[k] == undefined)
            {
               m[k] = row;
            }
            else
            {
               m[k] = m[k] + ";" + row;
            }
            i = i + 1;
         }
         c = c + 1;
      }
      InventoryItem.XS_MAP = m;
      InventoryItem.XS_DATA = null;
   }
   static function XsFind(nameKey, iconId, weight)
   {
      if(InventoryItem.XS_MAP == null)
      {
         InventoryItem.XsBuild();
      }
      var k = String(nameKey);
      if(k.charAt(0) == "@")
      {
         k = k.substr(1);
      }
      k = k.toLowerCase() + "~" + String(iconId).toLowerCase();
      var v = InventoryItem.XS_MAP[k];
      if(v == undefined)
      {
         return undefined;
      }
      if(v.indexOf(";") < 0)
      {
         return v.split("|");
      }
      var alts = v.split(";");
      var i = 0;
      var p;
      while(i < alts.length)
      {
         p = alts[i].split("|");
         if(Math.abs(Number(p[9]) - weight) < 0.006)
         {
            return p;
         }
         i = i + 1;
      }
      return alts[0].split("|");
   }
   static function XsNum(s, mul)
   {
      if(s == undefined || s == "")
      {
         return InventoryItem.XS_NONE;
      }
      return Math.round(Number(s) * mul);
   }
   function XsApply(nameKey)
   {
      var none = InventoryItem.XS_NONE;
      this.X0 = none;
      this.X1 = none;
      this.X2 = none;
      this.X3 = none;
      this.X4 = none;
      this.X5 = none;
      this.X6 = none;
      this.XWash = none;
      this.XKind = "";
      this.XSlot = 0;
      this.XStr = 0;
      this.XAgi = 0;
      this.XWClass = -1;
      this.XArch = "";
      var p = InventoryItem.XsFind(nameKey,this.IconId,this.Weight);
      if(p == undefined)
      {
         return undefined;
      }
      this.XKind = p[1];
      if(p[13] != undefined)
      {
         this.XArch = p[13];
      }
      var kind = this.XKind;
      if(kind == "A" && p[10] != undefined && p[10] != "")
      {
         this.XSlot = Number(p[10]);
      }
      if(p[11] != undefined && p[11] != "")
      {
         this.XStr = Number(p[11]);
      }
      if(p[12] != undefined && p[12] != "")
      {
         this.XAgi = Number(p[12]);
      }
      if(kind == "W" && p[10] != undefined && p[10].charAt(0) == "w")
      {
         this.XWClass = Number(p[10].substr(1));
      }
      if(kind == "M")
      {
         return undefined;
      }
      if(kind == "P")
      {
         this.X4 = InventoryItem.XsShot(p[6]);
         this.X5 = InventoryItem.XsShot(p[7]);
         this.X6 = InventoryItem.XsShot(p[8]);
         return undefined;
      }
      var q = Number(this.Quality);
      if(!(q >= 1 && q <= 4))
      {
         q = 0;
      }
      var health = Number(this.Health);
      if(!(health >= 0 && health <= 1))
      {
         health = 1;
      }
      var worn = 0.9 - health;
      if(worn < 0)
      {
         worn = 0;
      }
      var strength = InventoryItem.XS_Q_STRENGTH[q] * (1 - 0.2 * worn);
      if(kind == "W")
      {
         if(this.MainStat > 0)
         {
            this.X4 = InventoryItem.XsScaled(p[6],strength);
            this.X5 = InventoryItem.XsScaled(p[7],strength);
            this.X6 = InventoryItem.XsScaled(p[8],strength);
         }
         return undefined;
      }
      this.X4 = InventoryItem.XsScaled(p[6],strength);
      this.X5 = InventoryItem.XsScaled(p[7],strength);
      this.X6 = InventoryItem.XsScaled(p[8],strength);
      if(this.IsHorseEquip)
      {
         return undefined;
      }
      var dirt = Number(this.Dirt);
      if(!(dirt >= 0 && dirt <= 1))
      {
         dirt = 0;
      }
      var blood = Number(this.Blood);
      if(!(blood >= 0 && blood <= 1))
      {
         blood = 0;
      }
      var clean = 1 - 0.8 * dirt - 0.06 * blood;
      if(clean < 0)
      {
         clean = 0;
      }
      var fine = InventoryItem.XS_Q_CHARISMA[q] * (1 - 0.08 * worn);
      this.X0 = InventoryItem.XsScaled(p[2],fine * clean);
      this.XWash = InventoryItem.XsScaled(p[2],fine);
      this.X1 = InventoryItem.XsHalf(p[3]);
      this.X2 = InventoryItem.XsHalf(p[4]);
      this.X3 = InventoryItem.XsNum(p[5],100);
   }
   static var XS_Q_STRENGTH = [1,0.59,0.725,0.86,1];
   static var XS_Q_CHARISMA = [0.84,0.45,0.58,0.71,0.84];
   static function XsScaled(s, factor)
   {
      if(s == undefined || s == "")
      {
         return InventoryItem.XS_NONE;
      }
      return Math.floor(Number(s) * factor + 0.5);
   }
   static function XsHalf(s)
   {
      if(s == undefined || s == "")
      {
         return InventoryItem.XS_NONE;
      }
      return Math.floor((Number(s) + 1) * 50 + 0.5);
   }
   static function XsShot(s)
   {
      if(s == undefined || s == "" || Number(s) <= 0)
      {
         return InventoryItem.XS_NONE;
      }
      return Math.round(Number(s));
   }
