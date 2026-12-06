package org.dsi.ifc.networking;
public interface DSIWLANListener extends org.dsi.ifc.base.DSIListener {
  void updateRole(int a, int v); void updateRFActive(int a, int v); void updateNodeList(Node[] n, int v);
  void updateProfile(Profile p, int v); void updateWlanEnabled(boolean e, int v); void updateStartupState(int s, int v);
  void updateTrustedNetworks(String[] n, String[] b, int[] s, int v); void updateDiscoveredNetwork(DiscoveredNetwork d, int v);
  void updateConnectedNetwork(String n, String b, int a, int v); void responseFactoryReset(int r); void responseSetRole(int r);
  void responseSetRFActive(int r); void responseSetProfile(int r); void responseNetworkSearch(int a, int r); void responseAbortSearch(int r);
  void responseConnectNetwork(String n, String b, int r); void responseDisconnectNetwork(String n, String b, int r);
  void responseDeleteTrustedNetwork(String n, String b, int r); void responseActivateWps(int r); void updateWPSRunning(int a, int v);
  void updateWPSStoppedAndConnecting(String n, String b, int v);
}
