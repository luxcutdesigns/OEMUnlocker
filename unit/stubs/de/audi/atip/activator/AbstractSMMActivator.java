package de.audi.atip.activator;
public abstract class AbstractSMMActivator {
  protected de.audi.atip.statemachine.SMModule[] smmList;
  protected de.audi.atip.base.IFrameworkAccess framework;
  protected org.osgi.framework.BundleContext bundleContext;
  protected int[] reqActionProxies;
  public AbstractSMMActivator() {}
  public void init() {}
}
