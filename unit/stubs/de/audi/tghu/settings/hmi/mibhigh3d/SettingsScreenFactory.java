package de.audi.tghu.settings.hmi.mibhigh3d;
import de.audi.atip.hmi.view.*;
/** stand-in for the firmware Settings screen factory (compile only; shapes from rom.classes) */
public class SettingsScreenFactory extends AbstractScreenFactory {
  public SettingsScreenFactory(de.audi.atip.base.IFrameworkAccess f) {}
  protected Screen createScreen(int a, int b) { return null; }
  public void executeCondition(int a, int b, HMIView[] v, int c) {}
  public de.audi.tghu.hmi.view.AbstractWidget getRefWidget(int x, int i, SettingsScreenFactory f) { return null; }
  public Screen[] getPartialPopupStubs(int a) { return null; }
  public Screen getPartialPopup(int a, int b, SettingsScreenFactory f) { return null; }
}
