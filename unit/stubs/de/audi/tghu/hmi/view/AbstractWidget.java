package de.audi.tghu.hmi.view;
public class AbstractWidget {
  public String getWidgetName() { return null; }
  public void add(AbstractWidget w) {}
  public void remove(AbstractWidget w) {}
  public void setEvent(int e) {}
  public void setVisible(boolean b) {}
  public boolean isVisible() { return false; }
  public void setEnabled(boolean b) {}
  public boolean isEnabled() { return false; }
  public void setColors(int[][] c) {}
  public void setWidgetName(String s) {}
  public java.util.List getChildren() { return null; }
  public void setParent(AbstractWidget p) {}
  public void disconnecting() {}
  public void connected(InitializationContext c) {}
  // v74 (Ds1Canvas): members as in the unit's AbstractWidget (rom.classes); render is abstract there
  protected HMITerminalImpl terminal;
  protected fi.hybrid.hwg.Composite[] composites;
  protected boolean[] compositeDirty;
  protected int depth, parentCompositeID;
  protected float opacity;
  protected fi.hybrid.hwg.Font[] fonts;
  public void render(RedrawContext c) {}
  protected int getCompositeCount() { return 0; }
  public void setCompositesDirty(boolean b) {}
  public void triggerRepaint() {}
  public int getX() { return 0; }
  public int getY() { return 0; }
  public int getWidth() { return 0; }
  public int getHeight() { return 0; }
  public void setBounds(int x, int y, int w, int h) {}
}
