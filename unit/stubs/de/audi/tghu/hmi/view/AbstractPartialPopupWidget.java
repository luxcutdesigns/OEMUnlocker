package de.audi.tghu.hmi.view;
public class AbstractPartialPopupWidget extends AbstractWidget implements de.audi.atip.hmi.view.Screen {
  public int getID() { return 0; }
  public void setID(int i) {}
  public void setPriority(int i) {}
  public void setAutoHideTime(int i) {}
  public void restartAutoHideTimer() {}
  public void setConsumeDDSPress(int i) {}
  public void setConsumeHKReturn(int i) {}
  public void setConsumeKeyTurned(int i) {}
  public void setSlot(int i) {}
  public void setScreenFactory(de.audi.atip.hmi.view.AbstractScreenFactory f) {}
}
