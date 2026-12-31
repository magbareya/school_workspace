public class Instrument
{
    protected string name;
    protected int price;

    public Instrument(string name, int price)
    {
        this.name = name;
        this.price = price;
    }

    public virtual string Sound()
    {
        return "...";
    }

    public string Card()
    {
        return this.name + ": " + this.Sound();
    }
}

public class Guitar : Instrument
{
    private int strings;

    public Guitar(string name, int strings) : base(name, 300)
    {
        this.strings = strings;
    }

    public override string Sound()
    {
        return "Strum";
    }

    public int GetStrings()
    {
        return this.strings;
    }
}

public class Drum : Instrument
{
    public Drum(string name) : base(name, 150)
    {
    }

    public override string Sound()
    {
        return "Boom";
    }
}

public class Band
{
    private Instrument[] items;
    private int count;

    public Band(int max)
    {
        this.items = new Instrument[max];
        this.count = 0;
    }

    public void Add(Instrument item)
    {
        this.items[this.count] = item;
        this.count++;
    }

    public void Play()
    {
        for (int i = 0; i < this.count; i++)
        {
            Console.WriteLine(this.items[i].Card());
        }
    }
}
