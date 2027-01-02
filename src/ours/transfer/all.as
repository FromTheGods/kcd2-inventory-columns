// The chest and loot screen: "Transfer all items" moves what shows, and leaves what does not.
// The game's own "Transfer all items" moves a whole side and asks this screen nothing. So while a
// tab or the red hand leaves something out, the mod's script keeps the held key from the game and
// calls fc_xsTransfer here when the key comes up (see src/lua/inventory_columns.lua).
// How the move is made: the game moves what it was last told is picked. Told about many rows at
// once it takes them for one pile, and asks how many in its amount box. That question is answered
// here with "all of them" and the box is not drawn.
// Spliced into that screen's main script by build.py (see tools/scripts/splice.py).
function fc_xsAskAll()
{
   // the side in view, and whether something on it is left out (1) or everything shows (0)
   var hides = ItemView.XS_STOLEN != 0 || GetData(g_Idx).CurrentFilter != InvEnum.FILTER_ALL;
   flash.external.ExternalInterface.call("onXsEvent","side:" + Number(g_Idx) + ":" + (hides ? 1 : 0),0);
}
// all: 1 for a held key (every row that shows), 0 for a tap (the picked row, as the game does it).
function fc_xsTransfer(all)
{
   if(g_XsMove != undefined || g_ModalDialogAmount || g_ModalDialogInfo)
   {
      return undefined;
   }
   var item = GetData(g_Idx).FocusedItem;
   if(Number(all) != 1)
   {
      if(item)
      {
         XsTellPicked(item.GetStackIds());
         flash.external.ExternalInterface.call("onDoubleClicked",item.Id,g_Idx);
      }
      return undefined;
   }
   var ids = XsShownIds(g_Idx);
   if(ids == "")
   {
      return undefined;
   }
   g_XsMove = {at:getTimer(),idx:g_Idx,first:ids.split("|")[0],max:undefined,said:false,done:false};
   g_XsMoveTimer = setInterval(XsMoveStep,50);
   XsTellPicked(ids);
   flash.external.ExternalInterface.call("onDoubleClicked",ids,g_Idx);
}
function XsTellPicked(ids)
{
   flash.external.ExternalInterface.call("onFocusChanged",ids,false,false,g_Idx);
}
// The ids of every row that shows, a pile's own ids included. On the player's side what is in one
// of the three outfits stays: the game asks before it moves those, and this does not ask.
function XsShownIds(idx)
{
   var rows = GetData(idx).GetViewArray();
   var ids = [];
   var i = 0;
   while(i < rows.length)
   {
      if(!rows[i].IsHeading && !(idx == InvEnum.TRANSFER_IDX_FIRST && rows[i].OutfitPresence > 0))
      {
         ids.push(rows[i].GetStackIds());
      }
      i = i + 1;
   }
   return ids.join("|");
}
// The game opens its amount box. True: the question is for our move, so no box.
function XsAmountAsked(max)
{
   if(g_XsMove == undefined || g_XsMove.max != undefined)
   {
      return false;
   }
   g_XsMove.max = max;
   g_XsMove.at = getTimer();
   return true;
}
// The game shuts its amount box. True: it was the one that was never drawn.
function XsAmountShut()
{
   if(g_XsMove == undefined || g_XsMove.max == undefined)
   {
      return false;
   }
   g_XsMove.done = true;
   return true;
}
function XsMoveStep()
{
   if(g_XsMove.max != undefined && !g_XsMove.said)
   {
      g_XsMove.said = true;
      flash.external.ExternalInterface.call("onAmountDialogConfirmClicked");
      return undefined;
   }
   // A single thing is moved without the question: that move is over when it has left its side.
   // No later, or the next amount box, which is the player's, would be taken for ours.
   var gone = g_XsMove.max == undefined && !GetData(g_XsMove.idx).Childrens.Contain(g_XsMove.first);
   if(gone || g_XsMove.done || getTimer() - g_XsMove.at > 1000)
   {
      XsMoveEnd();
   }
}
function XsMoveEnd()
{
   if(g_XsMove == undefined)
   {
      return undefined;
   }
   clearInterval(g_XsMoveTimer);
   g_XsMove = undefined;
   // the game still has all those rows as picked, and a double click would move what is left of them
   var item = GetData(g_Idx).FocusedItem;
   XsTellPicked(item ? item.GetStackIds() : "");
}
