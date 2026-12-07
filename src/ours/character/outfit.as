// The character panel: lets the Lua script press "next outfit".
// Spliced into that screen's main script by build.py (see tools/scripts/splice.py).
function fc_xsOutfitNext()
{
   flash.external.ExternalInterface.call("onOutfitClicked",Enum.OUTFIT_NEXT);
}
