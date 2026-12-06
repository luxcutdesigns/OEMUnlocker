package org.dsi.ifc.base;
public interface DSIBase {
  void setNotification(int[] a, DSIListener l);
  void setNotification(int a, DSIListener l);
  void setNotification(DSIListener l);
  void clearNotification(DSIListener l);
}
