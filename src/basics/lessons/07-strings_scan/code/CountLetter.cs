using System;

class Program
{
    // Returns how many times c appears in s
    public static int CountLetter(string s, char c)
    {
        int count = 0;
        for (int i = 0; i < s.Length; i++)
        {
            if (s[i] == c)
            {
                count++;
            }
        }
        return count;
    }

    public static void Main()
    {
        string word = Console.ReadLine();
        char letter = char.Parse(Console.ReadLine());
        Console.WriteLine(CountLetter(word, letter));
    }
}
