"
I am a letter whose `#summary` is a number: the pages of the letter. That was right as long as `PlantedDocument` had no `#summary` of its own.

```smalltalk
PlantedLetter new summary
```
"
Class {
	#name : 'PlantedLetter',
	#superclass : 'PlantedDocument',
	#category : 'Planted-Override',
	#package : 'Planted-Override'
}

{ #category : 'accessing' }
PlantedLetter >> summary [
	"The number of pages."

	^ 2
]
