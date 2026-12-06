package de.audi.tghu.system.hmi.mibhigh3d;
import de.audi.atip.hmi.view.*;
/** stand-in for the firmware System screen factory (compile only; shapes from rom.classes) */
public class SystemScreenFactory extends AbstractScreenFactory {
  public SystemScreenFactory(de.audi.atip.base.IFrameworkAccess f) {}
  protected Screen createScreen(int a, int b) { return null; }
  public void executeCondition(int a, int b, HMIView[] v, int c) {}
  public de.audi.tghu.hmi.view.AbstractWidget getRefWidget(int x, int i, SystemScreenFactory f) { return null; }
  public Screen[] getPartialPopupStubs(int a) { return null; }
  public Screen getPartialPopup(int a, int b, SystemScreenFactory f) { return null; }
}
