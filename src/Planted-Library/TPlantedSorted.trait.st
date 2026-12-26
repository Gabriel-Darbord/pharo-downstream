"
I am a part of the planted library, which stands for Pharo when the tool is tested. The planted change removes me.

```smalltalk
Object << #MySortedStore
	traits: { TPlantedSorted };
	package: 'MyPackage'
```
"
Trait {
	#name : 'TPlantedSorted',
	#category : 'Planted-Library',
	#package : 'Planted-Library'
}

{ #category : 'accessing' }
TPlantedSorted >> sorted [

	^ #(  )
]
