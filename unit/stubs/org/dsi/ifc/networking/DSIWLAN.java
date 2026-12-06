package org.dsi.ifc.networking;
public interface DSIWLAN extends org.dsi.ifc.base.DSIBase {
  void setRole(int r); void setRFActive(boolean a); void requestNetworkSearch(int a, int b); void requestAbortSearch();
  void requestConnectNetwork(String name, String bssid, String key, int security);
  void requestDisconnectNetwork(String name, String bssid);
}
