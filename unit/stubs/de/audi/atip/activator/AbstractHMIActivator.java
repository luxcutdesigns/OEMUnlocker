package de.audi.atip.activator;
public abstract class AbstractHMIActivator {
  public AbstractHMIActivator(int id, String name, String skin) {}
  public de.audi.atip.base.IFrameworkAccess getFramework() { return null; }
  protected abstract de.audi.atip.hmi.view.AbstractScreenFactory getScreenFactory();
}
